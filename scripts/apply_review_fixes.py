"""Corrections of the full database review of 2026-12-29 (findings: scripts/review_db.py, report: data/database_review.md).

Each block fixes one class of error found by comparing the database with its sources again; nothing is estimated.
 1. vitamin_a_bda     vitamin A of BDA-IEO ("Retinolo eq. (RE)") was not read: added where missing (not for shallot, see
                      metadata.source_conflicts "shallot_vitamin_a").
 2. vitamin_a_unit    USDA gives vitamin A as RAE, CREA/BDA and the label (Reg. 1169/2011) as retinol equivalents (RE):
                      converted, RE = retinol + beta-carotene/6 + (alpha-carotene + beta-cryptoxanthin)/12; where USDA does
                      not list the carotenes, RE = 2 x RAE (plants contain no retinol).
 3. edible_portion    draft values with no source -> null (kept in draft_legacy_values.json).
 4. garden calendar   celeriac, quince, redcurrant, prickly pear from Orto da Coltivare (config/pending_verification_curated.json).
 5. seasonality       perishable produce (CASE1) realigned to the verified harvest months (they had been aligned to draft months):
                      season = harvest months + months on which at least two calendars fully agree; national series = union of
                      the areas; harvest months next to the season but marked off season -> early / end of season; coconut ->
                      not applicable (imported); Mediterranean zone "derived from South and Islands" = South and Islands.
 6. storage           Kader class of apricot, pear, plum; fig; duplicated kiwi note; "compatible" lists without pairs to keep
                      apart; English chilling notes of tomato and melon.
 7. texts             Italian decimal commas; wording; source notes saying "no peak" where the curve has an estimated one; moved links; source notes in English; source key of the varieties.
 8. images            licence of one celery photo; one duplicated chives photo.
Idempotent. Usage:  python scripts/apply_review_fixes.py [--write]   (after apply_storage_state.py; then
estimate_zone_gaps.py and the final steps from build_source_registry.py on). Without --write it only prints the changes.
"""
import re
import sys

from apply_pending_verification import ZKEYS, general_note, sun
from apply_seasonality_curve import AREAS, CASE1, POS, STORAGE, basis_text, curve
from common import CONFIG, DATA, RAW, ROOT, add_discrepancy, finalize_completeness, load_json, mark_enriched, save_json
from enrich_chilling import set_na
from enrich_nutrition import fetch_bda
from review_db import fdc_all
from sync_nutrient_mentions import rebuild

O, P, S, K, E = "out_of_season", "primizie", "in_season", "peak_season", "end_of_season"
LET = {S: "S", K: "P", P: "p", E: "f", O: ".", "from_storage": "C", "not_applicable": "x"}
NUT = "nutrition_and_sustainability"
CAL = "agricultural_calendar_italy"
NEW_CALENDARS = ("sedano_rapa_celeriac", "mela_cotogna_quince", "ribes_redcurrant", "fico_d_india_prickly_pear")
DRAFT_EDIBLE = ("cavolo_nero_black_kale", "cavolo_rapa_kohlrabi", "pastinaca_parsnip", "topinambur_jerusalem_artichoke")
IT_MONTHS = ["GENNAIO", "FEBBRAIO", "MARZO", "APRILE", "MAGGIO", "GIUGNO", "LUGLIO", "AGOSTO", "SETTEMBRE", "OTTOBRE", "NOVEMBRE", "DICEMBRE"]
TIDY = {"patata_dolce_sweet_potato": [("it", "tiamina e potassio e fibre", "tiamina, potassio e fibre"),
                                      ("en", "thiamin and potassium and fibre", "thiamin, potassium and fibre")],
        "valerianella_corn_salad": [("it", "potassio e ferro, con", "potassio e ferro (dati BDA-IEO), con"),
                                    ("en", "potassium and iron, with", "potassium and iron (BDA-IEO data), with")]}
LOG = []


def log(iid, what):
    LOG.append(f"{iid}: {what}")


def sh(v):
    return "".join(LET.get(x, "?") for x in v) if v else "null"


def note(it, text):
    dc = it["data_completeness"]
    if text not in dc["notes"]:
        dc["notes"] = (dc["notes"] + " " + text).strip()


# ------------------------------------------------------------------ vitamin A
def set_vitamin_a(it, amount, source):
    n = it[NUT]
    pct = round(amount / 800 * 100, 1)
    e = next((v for v in n["vitamins"] if v.get("key") == "vitamin_a"), None)
    if e and e["amount"] == amount and e["percent_nrv"] == pct:
        return False
    log(it["id"], f"vitamin A {e['amount'] if e else None} -> {amount} µg RE ({pct}% NRV, {source})")
    if not e:
        e = {"name": "Vitamina A (Retinolo Eq.)", "name_en": "Vitamin A (Retinol Eq.)", "unit": "µg", "key": "vitamin_a"}
        n["vitamins"].insert(0, e)
    e.update({"amount": amount, "percent_nrv": pct, "source": source})
    cl = n["nutrition_claims_eu"]
    for lang, hi, so, nm in (("it", "Ad Alto Contenuto di ", "Fonte di ", "Vitamina A"), ("en", "High ", "Source of ", "Vitamin A")):
        lst = [c for c in cl[lang] if c not in (hi + nm, so + nm)]
        macro = {"Ad Alto Contenuto di Fibre", "Ad Alto Contenuto di Proteine", "Fonte di Fibre", "Fonte di Proteine",
                 "High Fibre", "High Protein", "Source of Fibre", "Source of Protein"}
        micro_hi = [i for i, c in enumerate(lst) if c.startswith(hi) and c not in macro]
        micro_so = [i for i, c in enumerate(lst) if c.startswith(so) and c not in macro]
        if pct >= 30:
            lst.insert((micro_hi or micro_so or [len(lst)])[0], hi + nm)
        elif pct >= 15:
            lst.insert(micro_so[0] if micro_so else len(lst), so + nm)
        cl[lang] = lst
    if pct >= 15:
        t = n["health_benefits_and_curiosities"]
        new = {"it": rebuild(t["it"], cl["it"], "it"), "en": rebuild(t["en"], cl["en"], "en")}
        for lang, a, b in TIDY.get(it["id"], []):                  # the rebuilt sentence, made readable again
            new[lang] = new[lang].replace(a, b)
        if new != t:
            log(it["id"], f"text: {new['it'][:170]} | {new['en'][:170]}")
            n["health_benefits_and_curiosities"] = new
    mark_enriched(it, [f"{NUT}.vitamins", f"{NUT}.nutrition_claims_eu"])
    return True


def vitamin_a(items, idx):
    for iid, it in items.items():
        vit = it[NUT]["vitamins"]
        cur = next((v for v in vit if v.get("key") == "vitamin_a"), None)
        code = (idx[iid]["sources"].get("bda_ieo") or {}).get("code")
        if (cur is None or cur["source"] == "bda_ieo") and code and iid != "scalogno_shallot" and f"BDA-IEO {code}" in (it[NUT]["data_basis"] or {}).get("it", ""):
            x = fetch_bda(code)["values"].get("vit_a")
            if x and x["v"]:
                set_vitamin_a(it, x["v"], "bda_ieo")
        elif cur and cur["source"] == "usda_fdc":
            urls = " ".join(it["sources_by_topic"]["other_urls"]) + (it[NUT]["data_basis"] or {}).get("en", "")
            fid = (it["sources_by_topic"]["source_codes"].get("usda_fdc") or {}).get("fdc_id") or re.search(r"(?:fdcId |food-details/)(\d+)", urls).group(1)
            f = fdc_all()[str(fid)]
            if "321" in f:
                re_ = f.get("319", 0) + f["321"] / 6 + (f.get("322", 0) + f.get("334", 0)) / 12
            else:
                re_ = 2 * f["320"]
            if not (0.75 <= re_ / (2 * f["320"]) <= 1.35):        # RAE below 5 is rounded to the unit: the ratio is looser
                log(iid, f"CHECK RE {re_:.1f} vs 2 x RAE {2 * f['320']}")
            re_ = float(round(re_) if re_ >= 10 else round(re_, 1))
            if cur["amount"] == re_:
                continue                                          # already converted
            assert abs(f["320"] - cur["amount"]) < 0.51, (iid, f["320"], cur["amount"])
            set_vitamin_a(it, re_, "usda_fdc")
            note(it, f"Vitamina A: USDA FDC {fid} dà {f['320']:g} µg RAE; convertita in retinolo equivalenti (RE = retinolo + beta-carotene/6 + "
                     "altri caroteni/12, come CREA e Reg. UE 1169/2011).")


# ------------------------------------------------------------------ garden calendar
def garden(items):
    cfg = load_json(CONFIG / "pending_verification_curated.json")
    sea = load_json(CONFIG / "italy_seasonality_curated.json")["items"]
    for iid in NEW_CALENDARS:
        it, c = items[iid], cfg["calendar"][iid]
        if (it["seasonality"].get("italy_source") or {}).get("source") == "dop_igp_specifications":
            continue                                # replaced by the PDO specifications (apply_expansions.py)
        cal, enr = it[CAL], []
        before = str(cal)
        for z in AREAS:
            v = dict(c.get("national", {}))
            v.update((c.get("by_area") or {}).get(z, {}))
            new = {ZKEYS[k]: list(v[k]) if v.get(k) else None for k in ZKEYS}
            new["sowing_or_transplant_months"] = sorted({m for k in ("seed", "direct", "transplant") for m in v.get(k) or []}) or None
            new["cultivation_notes"] = None
            cal[z] = new
            enr += [f"{CAL}.{z}.{k}" for k, x in new.items() if x]
        ag = c["agronomic"]
        cal["agronomic_params"] = {"sowing_depth_cm": None, "plant_spacing_cm": {"between_rows": ag["rows"], "between_plants": ag["plants"]},
                                   "sun_exposure": sun(ag["sun"]), "lunar_phase_advice": None}
        cal["cultivation_notes"] = general_note(ag, [tuple(c["note"])] if c.get("note") else [])
        enr += [f"{CAL}.agronomic_params", f"{CAL}.cultivation_notes"]
        set_na(it, [f"{CAL}.agronomic_params.lunar_phase_advice"] + [f"{CAL}.{z}.cultivation_notes" for z in AREAS]
               + ([f"{CAL}.agronomic_params.sowing_depth_cm"] if iid in cfg["trees_no_sowing_depth"] else []))
        for _key, url, q in c["refs"]:
            note(it, f"Calendario dell'orto, citazione (Orto da Coltivare): \"{q}\"")
            urls = it["sources_by_topic"].setdefault("agricultural_calendar_urls", [])
            if url not in urls:
                urls.append(url)
        # Italian seasonality from the same sheet
        s, k = it["seasonality"], sea[iid]
        base = [S if m + 1 in k["S"] else O for m in range(12)]
        only = k.get("areas")
        s["italy_macro_areas"] = {a: curve(base, set(k["S"]), iid in STORAGE) if not only or a in only else None for a in AREAS}
        s["italy_national"] = curve(base, set(k["S"]), iid in STORAGE)
        s["italy_source"] = {"source": k["source"], "url": k["url"]}
        rule = k.get("rule") or ("", "")
        scope = ("Periodo valido per Sud e Isole", "Period for the South and Islands") if only else \
                ("Calendario unico applicato alle tre macro-aree", "One calendar applied to all three macro-areas")
        s["derivation_notes"] = {"it": "Fonte: Orto da Coltivare (Periodo di raccolta)." + (f" Resa: {rule[0]}." if rule[0] else "") + f" {scope[0]}.",
                                 "en": "Source: Orto da Coltivare (Harvest period)." + (f" Rendering: {rule[1]}." if rule[1] else "") + f" {scope[1]}."}
        s["curve_basis"] = basis_text([], False)
        note(it, f"Stagionalità italiana, citazione da Orto da Coltivare: \"{k['quote']}\"")
        mark_enriched(it, enr + ["seasonality.italy_macro_areas", "seasonality.italy_national"])
        if str(cal) != before:
            log(iid, f"garden calendar and Italian season {sh(s['italy_national'])} (areas: {only or 'all'})")


# ------------------------------------------------------------------ seasonality
def agreed_months(src):
    """Months in season for every general calendar (WWF, Greenpeace, Altroconsumo, EUFIC-Italy), with at least two of them."""
    sets = []
    if src.get("wwf_row"):
        sets.append({int(m) for m, x in WWF[src["wwf_row"]]["months"].items() if x == "in_season"})
    key = [k for k in GP if k.split(":", 1)[1] == src.get("greenpeace_name")]
    if key:
        sets.append({IT_MONTHS.index(m) + 1 for m in GP[key[0]]})
    if src.get("altroconsumo_url"):
        p = RAW / "altroconsumo" / (src["altroconsumo_url"].rstrip("/").rsplit("/", 1)[-1] + ".json")
        a = load_json(p)["months"] if p.exists() else {}
        if a:
            sets.append({int(m) for m, x in a.items() if x == "in_season"})
    if src.get("_eufic_it"):
        sets.append({m + 1 for m, x in enumerate(src["_eufic_it"]) if x})
    return set.intersection(*sets) if len(sets) >= 2 else set()


def seasonality(items, idx):
    for iid, it in items.items():
        s, cal = it["seasonality"], it[CAL]
        ita = s.get("italy_macro_areas") or {}
        hv = {a: set((cal.get(a) or {}).get("harvest_months") or []) for a in AREAS}
        old = {a: list(ita[a]) if ita.get(a) else None for a in AREAS} | {"national": list(s["italy_national"]) if s.get("italy_national") else None}
        if iid == "cocco_coconut":
            for a in AREAS:
                ita[a] = ["not_applicable"] * 12
            s["italy_national"] = ["not_applicable"] * 12
            if (s.get("eufic_zone_sources") or {}).get("mediterranean", {}).get("source") == "derived_italy_sud_isole":
                s["eufic_climatic_zones"]["mediterranean"] = None
                s["eufic_zone_sources"].pop("mediterranean")
            s.pop("curve_basis", None)
            note(it, "Stagionalità italiana: solo Altroconsumo indica il cocco disponibile tutto l'anno, cioè d'importazione; senza una fonte di "
                     "produzione italiana la stagionalità non è applicabile (stessa regola degli altri frutti esotici).")
        elif iid in CASE1 and iid not in NEW_CALENDARS and all(ita.get(a) and hv[a] for a in AREAS):
            src = dict(idx[iid]["sources"], _eufic_it=(s.get("eufic_by_country") or {}).get("Italy"))
            agreed, changed = agreed_months(src), []
            for a in AREAS:
                pos = {m + 1 for m in range(12) if ita[a][m] in POS}
                if hv[a] <= pos and pos <= hv[a] | agreed:
                    continue                                    # already consistent with the verified harvest
                want = hv[a] | agreed
                ita[a] = curve([S if m + 1 in want else O for m in range(12)], hv[a], False)
                changed.append(f"case1:{a}")
            nat = s.get("italy_national")
            union = {m + 1 for a in AREAS for m in range(12) if ita[a][m] in POS}
            if nat and (changed or not {m + 1 for m in range(12) if nat[m] in POS} <= union):
                s["italy_national"] = curve([S if m + 1 in union else O for m in range(12)], set().union(*hv.values()), False)
            if changed:
                s["curve_basis"] = basis_text([f"case1:{a}" for a in AREAS], False)
        else:
            voted = not (s.get("curve_basis") or {}).get("it") or s["curve_basis"]["it"].startswith("Curva dal voto")
            hit = {}
            for a in AREAS:
                v = ita.get(a)
                if iid == "indivia_belga_belgian_endive":       # the harvest is the root, forced for about a month
                    continue
                if not v or v[0] == "not_applicable" or all(x in POS for x in v):
                    continue
                before, after = set(), set()
                for m in sorted(hv[a]):
                    i = m - 1
                    if v[i] != O:
                        continue
                    f = next((d for d in range(1, 12) if all((i + j) % 12 + 1 in hv[a] for j in range(d)) and v[(i + d) % 12] != O), None)
                    b = next((d for d in range(1, 12) if all((i - j) % 12 + 1 in hv[a] for j in range(d)) and v[(i - d) % 12] != O), None)
                    if f is not None and (b is None or f <= b):
                        before.add(i)
                    elif b is not None:
                        after.add(i)
                if not before and not after:
                    continue
                hit[a] = before | after
                if voted:
                    for i in before:
                        v[i] = P
                    for i in after:
                        v[i] = E
                else:
                    keep = [S if x != O or i in hit[a] else O for i, x in enumerate(v)]
                    ita[a] = curve(keep, hv[a], iid in STORAGE)
            nat = s.get("italy_national")
            if nat and len(hit) == 3:
                common = set.intersection(*hit.values())
                if common and voted:
                    for i in common:
                        if nat[i] == O:
                            nat[i] = ita["nord"][i]
                elif common:
                    s["italy_national"] = curve([S if x != O or i in common else O for i, x in enumerate(nat)], set().union(*hv.values()), iid in STORAGE)
        # Mediterranean zone derived from South and Islands: same series
        z = s.get("eufic_climatic_zones") or {}
        if (s.get("eufic_zone_sources") or {}).get("mediterranean", {}).get("source") == "derived_italy_sud_isole" and ita.get("sud_isole") \
                and z.get("mediterranean") != ita["sud_isole"]:
            log(iid, f"Mediterranean zone {sh(z['mediterranean'])} -> {sh(ita['sud_isole'])} (= South and Islands)")
            z["mediterranean"] = list(ita["sud_isole"])
        for a in list(AREAS) + ["national"]:
            new = s["italy_national"] if a == "national" else ita.get(a)
            if new != old[a]:
                log(iid, f"{a:9} {sh(old[a])} -> {sh(new)}  harvest {sorted(hv.get(a) or [])}")
                mark_enriched(it, ["seasonality.italy_macro_areas", "seasonality.italy_national"])


# ------------------------------------------------------------------ storage
def storage(items):
    chill = load_json(CONFIG / "hb66_chilling_freezing.json")["chilling"]
    for iid in ("albicocca_apricot", "pera_pear", "susina_plum"):
        ph = items[iid]["ripening_and_storage"]["postharvest_physiology"]
        if ph["respiration_rate_class"] != "moderate":
            log(iid, f"respiration class {ph['respiration_rate_class']} -> moderate (Kader table)")
            add_discrepancy(items[iid], "ripening_and_storage.postharvest_physiology.respiration_rate_class", ph["respiration_rate_class"], "moderate",
                            "USDA HB66, Table 1 'Respiratory Metabolism' (Kader)", "adottata la classe della tabella di Kader")
            ph["respiration_rate_class"] = "moderate"
    for iid, it in items.items():
        r = it["ripening_and_storage"]
        e = r["ethylene_compatibility"]
        if e.get("ethylene_production_class") in ("moderate", "high", "very_high", "extremely_high") and e.get("produces_ethylene") is False:
            log(iid, "produces_ethylene False -> True")
            e["produces_ethylene"] = True
        ci = r["postharvest_physiology"].get("chilling_injury") or {}
        extra = (chill.get(iid) or {}).get("note_en")
        if extra and ci.get("symptoms") and extra not in ci["symptoms"]["en"]:
            ci["symptoms"]["en"] += f" ({extra})"
            log(iid, "English chilling note added")
    n = items["kiwi_kiwifruit"]["ripening_and_storage"]["ethylene_compatibility"]["compatibility_notes"]
    c = load_json(CONFIG / "ethylene_curated.json")["items"]["kiwi_kiwifruit"]["note"]
    for lang, good, bad in (("it", c[0], c[0].replace("dai prodotti sensibili", "dagli alimenti sensibili")),
                            ("en", c[1], c[1].replace("sensitive produce", "sensitive foods"))):
        t = n[lang].replace(bad, "").rstrip()
        if t != n[lang]:
            log("kiwi_kiwifruit", f"duplicated ethylene note removed ({lang})")
        n[lang] = t if good in t else t + " " + good
    keep = {iid: set(it["ripening_and_storage"]["ethylene_compatibility"].get("keep_away_from") or []) for iid, it in items.items()}
    for iid, it in items.items():
        sc = it["ripening_and_storage"].get("storage_compatibility")
        if sc:
            new = [x for x in sc["compatible_with"] if x not in keep[iid] and iid not in keep.get(x, set())]
            if new != sc["compatible_with"]:
                log(iid, f"compatible_with: removed {sorted(set(sc['compatible_with']) - set(new))}")
                sc["compatible_with"] = new


# ------------------------------------------------------------------ texts
DEC = re.compile(r"(?<![\d.])(\d+)\.(\d+)(?![\d.])")


def walk(o, fn):
    if isinstance(o, dict):
        return {k: walk(v, fn) for k, v in o.items()}
    if isinstance(o, list):
        return [walk(v, fn) for v in o]
    return fn(o) if isinstance(o, str) else o


def peak_notes(items):
    """Source note "no peak" of single-source calendars whose curve now has an estimated peak (after seasonality())."""
    for iid, it in items.items():
        s = it["seasonality"]
        d = s.get("derivation_notes") or {}
        if not any(K in (v or []) for v in (s.get("italy_macro_areas") or {}).values()) or not d.get("it"):
            continue
        new = {"it": re.sub(r"(; nessun picco \(una sola fonte\)|\. Nessun picco stimato)\.$", ". Picco stimato con la regola del database.", d["it"]),
               "en": re.sub(r"(; no peak \(single source\)|\. No peak estimated)\.$", ". Peak estimated with the database rule.", d["en"])}
        if new != d:
            s["derivation_notes"] = new
            log(iid, "source note: \"no peak\" -> peak estimated with the database rule")


def texts(db, items):
    cfg = load_json(CONFIG / "review_fixes.json")
    n = {"decimal comma": 0, "links and source notes": 0, "source key": 0}

    def fix(s):
        t = cfg["strings"].get(s, s)
        for a, b in cfg["urls"].items():
            t = t.replace(a, b)
        n["links and source notes"] += t != s
        return t
    for k in list(db):
        db[k] = walk(db[k], fix)
    items.clear()
    items.update({i["id"]: i for i in db["items"]})
    for iid, it in items.items():
        nu = it[NUT]
        for o in (((nu.get("environmental_footprint") or {}).get("sustainability_rating") or {}).get("basis"), (nu.get("protein_reference") or {}).get("claim_note"),
                  it["ripening_and_storage"].get("slow_down")):
            if isinstance(o, dict) and isinstance(o.get("it"), str):
                t = DEC.sub(r"\1,\2", o["it"])
                n["decimal comma"] += t != o["it"]
                o["it"] = t
        if iid in ("anguria_watermelon", "melograno_pomegranate"):
            def dec(o):
                if isinstance(o, dict):
                    for k, v in o.items():
                        if k == "it" and isinstance(v, str) and re.search(r"\d\.\d °C", v):
                            o[k] = re.sub(r"(\d)\.(\d) °C", r"\1,\2 °C", v)
                            n["decimal comma"] += 1
                        else:
                            dec(v)
                elif isinstance(o, list):
                    for v in o:
                        dec(v)
            dec(it["ripening_and_storage"])
        for v in it["italian_varieties_and_territories"].get("varieties_verification") or []:
            for x in v.get("sources") or []:
                if x.get("source_key") == "orto_da_coltivare":
                    x["source_key"] = "ortodacoltivare"
                    n["source key"] += 1
    t = items["tartufo_bianco_white_truffle"][NUT]["data_basis"]
    t["it"] = t["it"].replace("Alimento incluso su decisione dell'utente.", "Incluso come eccezione alla regola di ammissione.")
    t["en"] = t["en"].replace("Food included at the user's request.", "Included as an exception to the inclusion rule.")
    d = items["nocciola_hazelnut"]["seasonality"]["derivation_notes"]
    d["en"] = d["en"].replace("fresh nuts; dried ones keep all year.", "it must be dried after harvest; dried, it keeps all year.")
    m = db["metadata"]
    sm, cm = m["seasonality_method"], m["seasonality_curve_method"]
    sm["it"] = sm["it"].replace('i dati "(stored)" = prodotto locale da conservazione -> end_of_season.', 'i dati "(stored)" = prodotto conservato dopo la raccolta -> from_storage.')
    sm["en"] = sm["en"].replace("stored -> end of season.", "stored -> from storage.")
    add = (" Ai mesi di raccolta del caso 1 si aggiungono quelli in cui almeno due calendari sono tutti concordi. Un mese di raccolta vicino alla stagione "
           "ma votato da una sola fonte è «primizia» se la precede, «fine stagione» se la segue.",
           " In case 1, months on which at least two calendars all agree are added to the harvest months. A harvest month next to the season but "
           "supported by a single source is \"early season\" before it and \"end of season\" after it.")
    if add[0].strip() not in cm["it"]:
        cm["it"] += add[0]
        cm["en"] += add[1]
        log("metadata", "seasonality method texts updated")
    m["vitamin_a_note"] = {
        "it": "La vitamina A è espressa in retinolo equivalenti (RE), come nelle tabelle CREA e BDA-IEO e nel Reg. UE 1169/2011. USDA usa un'altra unità (RAE), "
              "che per i vegetali vale circa la metà: i valori USDA sono convertiti con RE = retinolo + beta-carotene/6 + altri caroteni/12.",
        "en": "Vitamin A is given in retinol equivalents (RE), as in the CREA and BDA-IEO tables and in Reg. (EU) 1169/2011. USDA uses another unit (RAE), "
              "about half as large for plants: USDA values are converted with RE = retinol + beta-carotene/6 + other carotenes/12."}
    for k, v in n.items():
        if v:
            log("texts", f"{k}: {v}")


# ------------------------------------------------------------------ images
def images(items, write):
    p = ROOT / "assets" / "images" / "_metadata.json"
    meta = load_json(p)
    lic = {"license": "CC BY-SA 3.0", "license_url": "https://creativecommons.org/licenses/by-sa/3.0/"}
    dirty = False
    for e in [meta.get("sedano_celery_06.jpg")] + [x for x in items["sedano_celery"]["images"]["image_details"] if x["filename"] == "sedano_celery_06.jpg"]:
        if e and e["license"] != lic["license"]:
            e.update(lic)
            dirty = True
            log("sedano_celery", "photo 06: licence CC BY 3.0 -> CC BY-SA 3.0")
    im, dup = items["erba_cipollina_chives"]["images"], "erba_cipollina_chives_07.jpg"      # same file as _06
    if dup in im["gallery"] and im["primary"] != dup:
        im["gallery"].remove(dup)
        im["image_details"] = [x for x in im["image_details"] if x["filename"] != dup]
        meta.pop(dup, None)
        dirty = True
        log("erba_cipollina_chives", "photo 07 removed from the gallery (same file as 06)")
        if write and (p.parent / dup).exists():
            (p.parent / "_removed").mkdir(exist_ok=True)
            (p.parent / dup).replace(p.parent / "_removed" / dup)
    if dirty and write:
        save_json(p, meta)


def main():
    global WWF, GP
    write = "--write" in sys.argv
    WWF, GP = load_json(RAW / "wwf_calendar.json")["rows"], load_json(RAW / "greenpeace_months.json")
    db = load_json(DATA / "database.json")
    legacy = load_json(DATA / "draft_legacy_values.json")
    idx = {i["id"]: i for i in load_json(DATA / "items_index.json")["items"]}
    items = {i["id"]: i for i in db["items"]}
    texts(db, items)
    vitamin_a(items, idx)
    for iid in DRAFT_EDIBLE:
        n = items[iid][NUT]
        if n["edible_portion_percentage"] is not None:
            log(iid, f"edible portion {n['edible_portion_percentage']}% had no source -> null")
            legacy["items"].setdefault(iid, {})[f"{NUT}.edible_portion_percentage"] = n["edible_portion_percentage"]
            note(items[iid], f"Parte edibile della bozza ({n['edible_portion_percentage']}%) senza fonte: tolta e conservata in draft_legacy_values.json.")
            n["edible_portion_percentage"] = None
    garden(items)
    seasonality(items, idx)
    peak_notes(items)
    storage(items)
    images(items, write)
    for it in db["items"]:
        finalize_completeness(it)
    if write:
        save_json(DATA / "database.json", db)
        save_json(DATA / "draft_legacy_values.json", legacy)
    print("\n".join(LOG))
    print(len(LOG), "changes", "(written)" if write else "(dry run)")


if __name__ == "__main__":
    main()
