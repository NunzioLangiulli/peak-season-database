"""Expansions decided after the database review of 2026-12-29 (data/database_review.md, section 6; owner's decisions of the same day).

 1. evidence      agricultural_calendar_italy.harvest_evidence: second Italian harvest source (PDO/PGI specifications, Sicilian
                  integrated-production rules), one record per designation or crop sheet with months, verbatim quote and link.
 2. calendar      harvest months still empty, filled from quotations already in use or from an official source, only in the
                  macro-area the source speaks about (declared approximation); three garden calendars from Orto da Coltivare.
 3. season        Italian season of escarole, curly endive, Belgian endive, gooseberry, king oyster mushroom; loquat, prickly pear
                  and citron corrected with official sources; single-source seasons extended by the month next to them that the
                  ministerial calendar adds (saltwort, watercress).
 4. imported      lychee and lime: not applicable in Italy (as coconut, avocado and the other imported fruit).
 5. dried         dried pulses, nuts and carob: every month outside the harvest is "from storage" (as cereals); almond and
                  hazelnut are also in season when eaten fresh (FRESH_NUTS, months of the ministerial calendar; that they mean
                  the fresh product is the owner's decision of 2026-12-29, the decree does not say it).
 6. chard         EUFIC "mangold" read together with "chard" and "swiss chard".
 7. beta_carotene shown among the compounds: BDA-IEO equivalents when they explain the vitamin A shown, USDA pure beta-carotene
                  when the vitamin A comes from USDA.
 8. crosscheck    seasonality.italy_crosscheck: months of the ministerial seasonality calendar (D.M. 10 March 2020).
 9. larn          LARN 5th revision (2024): the summary tables in local_sources/ are that edition; page link and wording.
Tables with quotes: config/expansions_2026_12.json, config/cam_calendar_2020.json.
Idempotent. Usage:  python scripts/apply_expansions.py [--write]        (after apply_review_fixes.py; then
apply_storage_availability_notes.py, enrich_zone_gaps_national.py, estimate_zone_gaps.py and the final steps)
                    python scripts/apply_expansions.py --check-quotes   (needs data/raw/)
"""
import json
import re
import sys

from apply_pending_verification import ZKEYS, general_note, sun
from apply_seasonality_curve import AREAS, POS, STORAGE, basis_text, curve
from apply_storage_state import DRY
from common import CONFIG, DATA, RAW, add_discrepancy, finalize_completeness, load_json, mark_enriched, save_json
from enrich_bioactives import FDC
from enrich_chilling import set_na
from enrich_nutrition import fetch_bda
from enrich_seasonality import ZONES, eufic_country_table, states
from review_db import fdc_all

O, P, S, E, C = "out_of_season", "primizie", "in_season", "end_of_season", "from_storage"
NA = "not_applicable"
LET = {S: "S", "peak_season": "K", P: "p", E: "f", O: ".", C: "C", NA: "x"}
CAL, NUT = "agricultural_calendar_italy", "nutrition_and_sustainability"
CFG = load_json(CONFIG / "expansions_2026_12.json")
CAM = load_json(CONFIG / "cam_calendar_2020.json")
IMPORTED = ("litchi_lychee", "lime_lime")
OVERRIDE = ("fico_d_india_prickly_pear",)           # official specifications replace the garden sheet
NAME = {"dm_cam_2020": ("calendario di stagionalità del Ministero dell'Ambiente (D.M. 10 marzo 2020)",
                        "seasonality calendar of the Italian Ministry of the Environment (Decree of 10 March 2020)"),
        "ortodacoltivare": ("Orto da Coltivare", "Orto da Coltivare"),
        "rivista_di_agraria": ("Rivista di Agraria", "Rivista di Agraria"),
        "dop_igp_specifications": ("disciplinari DOP Ficodindia dell'Etna e Ficodindia di San Cono", "PDO specifications Ficodindia dell'Etna and Ficodindia di San Cono"),
        "regione_sicilia_dpi": ("Regione Siciliana, disciplinare di produzione integrata", "Sicilian Region, integrated production rules")}
LARN_OLD, LARN_NEW = "https://sinu.it/tabelle-larn-2014/", "https://sinu.it/larn/"
DRY_BASIS = (" Negli altri mesi è disponibile da conservazione.", " In the other months it is available from storage.")
DRY_METHOD = (" Legumi secchi, frutta a guscio e carruba, come i cereali: tutti i mesi fuori dalla raccolta sono «da conservazione».",
              " Dried pulses, nuts and carob, like cereals: every month outside the harvest is \"from storage\".")
FRESH_NUTS = {"mandorla_almond": (6, 7, 8), "nocciola_hazelnut": (6, 7)}
FRESH_NOTE = (" Mesi del prodotto fresco ({}) dal calendario di stagionalità del Ministero dell'Ambiente (D.M. 10 marzo 2020), che non precisa se si tratta di prodotto fresco.",
              " Months of the fresh product ({}) from the seasonality calendar of the Italian Ministry of the Environment (Decree of 10 March 2020), which does not specify that they refer to the fresh product.")
FRESH_BASIS = (" Sono «di stagione» anche i mesi in cui si consuma fresco.", " The months when it is eaten fresh are also \"in season\".")
FRESH_SPAN = {(6, 7): ("giugno e luglio", "June and July"), (6, 7, 8): ("da giugno ad agosto", "June to August")}
LOG = []


def log(iid, what):
    LOG.append(f"{iid}: {what}")


def sh(v):
    return "".join(LET.get(x, "?") for x in v) if v else "null"


def note(it, text):
    dc = it["data_completeness"]
    if text not in dc["notes"]:
        dc["notes"] = (dc["notes"] + " " + text).strip()


def positive(v):
    return {m + 1 for m, x in enumerate(v or []) if x in POS}


# ------------------------------------------------------------------ 1. second harvest source
def evidence(items):
    for iid, recs in CFG["harvest_evidence"].items():
        cal = items[iid][CAL]
        out = []
        for r in recs:
            hv = (cal.get(r["macro_area"]) or {}).get("harvest_months")
            out.append({**r, "months_not_in_database": sorted(set(r["months"]) - set(hv)) if hv else None})
        if cal.get("harvest_evidence") != out:
            log(iid, f"harvest evidence: {len(out)} records")
            cal["harvest_evidence"] = out


# ------------------------------------------------------------------ 2. growing calendar
def calendar(items):
    for iid, c in CFG["calendar"].items():
        it = items[iid]
        cal, before, enr = it[CAL], json.dumps(it[CAL]), []
        for z in AREAS:
            v = dict(c.get("national", {}))
            v.update((c.get("by_area") or {}).get(z, {}))
            if not v:
                continue
            leaf = cal[z]
            for k, months in v.items():
                old = leaf.get(ZKEYS[k])
                if old == months or (old and iid not in OVERRIDE):
                    continue
                if old:
                    add_discrepancy(it, f"{CAL}.{z}.{ZKEYS[k]}", old, months, "dop_igp_specifications")
                leaf[ZKEYS[k]] = list(months)
                enr.append(f"{CAL}.{z}.{ZKEYS[k]}")
            sow = sorted({m for k in ("seedbed_sowing_months", "direct_sowing_months", "transplant_months") for m in leaf.get(k) or []})
            if sow and not leaf["sowing_or_transplant_months"]:
                leaf["sowing_or_transplant_months"] = sow
                enr.append(f"{CAL}.{z}.sowing_or_transplant_months")
        ag = c.get("agronomic")
        if ag and not (cal.get("agronomic_params") or {}).get("plant_spacing_cm"):
            cal["agronomic_params"] = {"sowing_depth_cm": None, "plant_spacing_cm": {"between_rows": ag["rows"], "between_plants": ag["plants"]},
                                       "sun_exposure": sun(ag["sun"]), "lunar_phase_advice": None}
            cal["cultivation_notes"] = general_note(ag, [tuple(c["note"])] if c.get("note") else [])
            enr += [f"{CAL}.agronomic_params", f"{CAL}.cultivation_notes"]
            set_na(it, [f"{CAL}.agronomic_params.lunar_phase_advice"]
                   + ([f"{CAL}.agronomic_params.sowing_depth_cm"] if iid != "indivia_belga_belgian_endive" else []))
        for key, url, q in c["refs"]:
            if key == "ortodacoltivare":
                note(it, f"Calendario dell'orto, citazione (Orto da Coltivare): \"{q}\"")
            urls = it["sources_by_topic"].setdefault("agricultural_calendar_urls", [])
            if url not in urls:
                urls.append(url)
        if json.dumps(cal) != before:
            log(iid, "calendar: " + ", ".join(f"{z} harvest {cal[z]['harvest_months']}" for z in AREAS if cal[z]["harvest_months"]))
            mark_enriched(it, enr)


# ------------------------------------------------------------------ 3-4. Italian season
def set_season(it, areas, nat, what):
    s = it["seasonality"]
    old = (s.get("italy_macro_areas"), s.get("italy_national"))
    if old == (areas, nat):
        return False
    log(it["id"], f"{what}: " + " ".join(f"{a} {sh((old[0] or {}).get(a))}->{sh(areas[a])}" for a in AREAS) + f" national {sh(old[1])}->{sh(nat)}")
    s["italy_macro_areas"], s["italy_national"] = areas, nat
    mark_enriched(it, ["seasonality.italy_macro_areas", "seasonality.italy_national"])
    return True


def season(items):
    for iid, c in CFG["season"].items():
        it, s = items[iid], items[iid]["seasonality"]
        hv = {a: set((it[CAL].get(a) or {}).get("harvest_months") or []) for a in AREAS}
        allh = set().union(*hv.values())
        if c.get("add"):                              # single-source season + the adjacent month of the ministerial calendar
            want = {a: positive(s["italy_macro_areas"][a]) | set(c["add"]) for a in AREAS}
            areas = {a: curve([S if m + 1 in want[a] else O for m in range(12)], hv[a], False) for a in AREAS}
            nat = curve([S if m + 1 in positive(s["italy_national"]) | set(c["add"]) else O for m in range(12)], allh, False)
            set_season(it, areas, nat, "season")
            extra = (" Mese aggiunto dal calendario di stagionalità del Ministero dell'Ambiente (D.M. 10 marzo 2020).",
                     " One month added from the seasonality calendar of the Italian Ministry of the Environment (Decree of 10 March 2020).")
            dn = s["derivation_notes"]
            if extra[0].strip() not in dn["it"]:
                dn["it"], dn["en"] = dn["it"].rstrip() + extra[0], dn["en"].rstrip() + extra[1]
            continue
        want, only = set(c["S"]), c.get("areas")
        if len(want) == 12:
            serie = [S] * 12
        else:
            serie = curve([S if m + 1 in want else O for m in range(12)], want if iid != "indivia_belga_belgian_endive" else set(), False)
        areas = {a: list(serie) if not only or a in only else None for a in AREAS}
        set_season(it, areas, list(serie), "season")
        if len(want) == 12:
            s.pop("curve_basis", None)
        else:
            s["curve_basis"] = basis_text([], False)
        if not c["source"]:                           # loquat: voted season (April-May) + June of two Italian sources
            add = (" Giugno aggiunto da Orto da Coltivare e dal calendario di stagionalità del Ministero dell'Ambiente (D.M. 10 marzo 2020).",
                   " June added from Orto da Coltivare and the seasonality calendar of the Italian Ministry of the Environment (Decree of 10 March 2020).")
            if add[0].strip() not in s["derivation_notes"]["it"]:
                s["derivation_notes"] = {"it": s["derivation_notes"]["it"].rstrip() + add[0], "en": s["derivation_notes"]["en"].rstrip() + add[1]}
            continue
        nm, rule = NAME[c["source"]], c.get("rule")
        scope = ("Periodo valido per Sud e Isole", "Period for the South and Islands") if only else \
                ("Calendario unico applicato alle tre macro-aree", "One calendar applied to all three macro-areas")
        s["derivation_notes"] = {"it": f"Fonte: {nm[0]}." + (f" Resa: {rule[0]}." if rule else "") + f" {scope[0]}.",
                                 "en": f"Source: {nm[1]}." + (f" Rendering: {rule[1]}." if rule else "") + f" {scope[1]}."}
        s["italy_source"] = {"source": c["source"], "url": c["url"]}
        note(it, f"Stagionalità italiana, citazione da {nm[0]}: \"{c['quote']}\"")
    for iid in IMPORTED:
        it, s = items[iid], items[iid]["seasonality"]
        if set_season(it, {a: [NA] * 12 for a in AREAS}, [NA] * 12, "imported"):
            s.pop("curve_basis", None)
            note(it, "Stagionalità italiana: i calendari indicano i mesi in cui il frutto importato si trova in vendita, non un raccolto italiano; "
                     "la stagionalità non è applicabile (stessa regola degli altri frutti esotici).")


# ------------------------------------------------------------------ 5. dried produce
def dried(items, meta):
    for iid in sorted(DRY):
        it, s = items[iid], items[iid]["seasonality"]
        ita = s.get("italy_macro_areas") or {}
        allh, new = set(), {}

        def serie(v, hv):
            if not v or len(positive(v)) == 12 and not hv and C not in v:
                return v                              # no harvest data: unchanged
            fresh = hv or {m + 1 for m, x in enumerate(v) if x in POS and x != C}
            fresh = set(fresh) | set(FRESH_NUTS.get(iid, ()))
            return [S if m + 1 in fresh else C for m in range(12)]
        for a in AREAS:
            hv = set((it[CAL].get(a) or {}).get("harvest_months") or [])
            allh |= hv
            new[a] = serie(ita.get(a), hv)
        nat = serie(s.get("italy_national"), allh)
        if set_season(it, new, nat, "dried"):
            cb = s.get("curve_basis")
            if cb and DRY_BASIS[0].strip() not in cb["it"]:
                cb["it"], cb["en"] = cb["it"].rstrip() + DRY_BASIS[0], cb["en"].rstrip() + DRY_BASIS[1]
        if iid in FRESH_NUTS:
            span = FRESH_SPAN[FRESH_NUTS[iid]]
            for field, text in (("curve_basis", FRESH_BASIS), ("derivation_notes", tuple(t.format(x) for t, x in zip(FRESH_NOTE, span)))):
                o = s[field]
                if text[0].strip() not in o["it"]:
                    o["it"], o["en"] = o["it"].rstrip() + text[0], o["en"].rstrip() + text[1]
                    log(iid, f"{field}: fresh months explained")
    for iid, it in items.items():                     # Mediterranean zone derived from South and Islands: same series
        s = it["seasonality"]
        sud = (s.get("italy_macro_areas") or {}).get("sud_isole")
        if (s.get("eufic_zone_sources") or {}).get("mediterranean", {}).get("source") != "derived_italy_sud_isole" or not sud:
            continue
        if s["eufic_climatic_zones"]["mediterranean"] != sud:
            log(iid, f"Mediterranean (derived) {sh(s['eufic_climatic_zones']['mediterranean'])} -> {sh(sud)}")
            if sud[0] == NA:
                s["eufic_climatic_zones"]["mediterranean"] = None
                s["eufic_zone_sources"].pop("mediterranean")
            else:
                s["eufic_climatic_zones"]["mediterranean"] = list(sud)
    m = meta["seasonality_curve_method"]
    if DRY_METHOD[0].strip() not in m["it"]:
        m["it"], m["en"] = m["it"].rstrip() + DRY_METHOD[0], m["en"].rstrip() + DRY_METHOD[1]


# ------------------------------------------------------------------ 6. chard
def chard(items, write):
    iid = "bietola_da_coste_swiss_chard"
    s = items[iid]["seasonality"]
    idx = load_json(DATA / "items_index.json")
    src = next(i for i in idx["items"] if i["id"] == iid)["sources"]
    if "mangold" not in src["eufic_keys"]:
        src["eufic_keys"].append("mangold")
        log(iid, "EUFIC keys: mangold added")
        if write:
            save_json(DATA / "items_index.json", idx)
    codes = items[iid]["sources_by_topic"].get("source_codes") or {}
    if codes.get("eufic_keys") and "mangold" not in codes["eufic_keys"]:
        codes["eufic_keys"] = list(codes["eufic_keys"]) + ["mangold"]
    fresh, stored = eufic_country_table(src["eufic_keys"], load_json(RAW / "eufic_fvlist.json"))
    zmap = load_json(CONFIG / "eufic_zone_map.json")["countries"]
    table = {c: fresh.get(c, [False] * 12) for c in sorted(set(fresh) | set(stored))}
    if s["eufic_by_country"] != table:
        log(iid, f"EUFIC countries added: {sorted(set(table) - set(s['eufic_by_country']))}")
        s["eufic_by_country"] = table
    for z in ZONES:
        cs = [c for c, v in zmap.items() if v["zone"] == z and c in fresh]
        if not cs or (s["eufic_zone_sources"].get(z) or {}).get("source", "eufic_map") != "eufic_map":
            continue
        sc = [sum(fresh[c][m] for c in cs) / len(cs) for m in range(12)]
        new = states(sc, [None] * 12, 2 if len(cs) >= 2 else 1)
        old = s["eufic_climatic_zones"][z]
        if old != new:
            log(iid, f"{z} {sh(old)} -> {sh(new)}  ({', '.join(cs)})")
            s["eufic_climatic_zones"][z] = new


# ------------------------------------------------------------------ 7. beta-carotene
def beta_carotene(items):
    for iid, it in items.items():
        n = it[NUT]
        vit = next((v for v in n["vitamins"] if v.get("key") == "vitamin_a"), None)
        if not vit or iid == "scalogno_shallot":      # shallot: metadata.source_conflicts "shallot_vitamin_a"
            continue
        new, code = None, (it["sources_by_topic"].get("source_codes") or {}).get("bda_ieo")
        if vit["source"] == "usda_fdc":
            f = FDC.get(iid)
            v = (fdc_all().get(str(f[0] if isinstance(f, tuple) else f)) or {}).get("321") if f else None
            if v and v >= 1:
                new = {"name": "Beta-carotene", "name_en": "Beta-carotene", "amount": v, "source": "usda_fdc"}
        elif code:
            fetch_bda(code)
            for fam in load_json(RAW / "bda" / f"{code}.json")["raw_components"]:
                for c in fam.get("components", []):
                    if not re.match(r"[ßβ]-carotene", c.get("dscomp", "").strip()):
                        continue
                    m = re.fullmatch(r"\s*(\d+(?:[.,]\d+)?)\s*", str(c.get("valore", "")))
                    v = float(m[1].replace(",", ".")) if m else 0
                    if v >= 1 and abs(v / 6 - vit["amount"]) <= max(1, 0.1 * vit["amount"]):
                        new = {"name": "Beta-carotene (Equivalenti)", "name_en": "Beta-carotene (Equivalents)", "amount": v, "source": "bda_ieo"}
        old = [b for b in n.get("bioactive_compounds") or [] if b["name"].startswith("Beta-carotene")]
        if not new:
            continue
        rec = {"name": new["name"], "name_en": new["name_en"], "amount": new["amount"], "unit": "µg", "percent_nrv": None,
               "source": new["source"], "group": "carotenoidi"}
        if old == [rec]:
            continue
        log(iid, f"beta-carotene {rec['amount']} µg ({rec['source']}; vitamin A {vit['amount']} µg, {vit['source']})")
        n["bioactive_compounds"] = [rec] + [b for b in n.get("bioactive_compounds") or [] if b not in old]
        mark_enriched(it, [f"{NUT}.bioactive_compounds"])


# ------------------------------------------------------------------ 8. ministerial calendar
def crosscheck(items):
    for iid, words in CFG["cam_entries"].items():
        s = items[iid]["seasonality"]
        months = [m for m in range(1, 13) if any(w in CAM["months"][str(m)][k] for w in words for k in ("frutta", "verdura"))]
        db = {m + 1 for v in (s.get("italy_macro_areas") or {}).values() for m, x in enumerate(v or []) if x in POS or x == C}
        rec = {"source": "dm_cam_2020", "url": CAM["url"], "entries": words, "months": months,
               "months_not_in_database": sorted(set(months) - db)}
        if s.get("italy_crosscheck") != rec:
            log(iid, f"ministerial calendar {months}, not in the database: {rec['months_not_in_database']}")
            s["italy_crosscheck"] = rec


# ------------------------------------------------------------------ 9. LARN 2024
def larn(db):
    n = 0

    def walk(o):
        nonlocal n
        for k, v in (o.items() if isinstance(o, dict) else enumerate(o)):
            if isinstance(v, str) and LARN_OLD in v:
                o[k] = v.replace(LARN_OLD, LARN_NEW)
                n += 1
            elif isinstance(v, (dict, list)):
                walk(v)
    walk(db)
    if n:
        log("database", f"LARN link replaced in {n} places")
    m = db["metadata"]["protein_reference_method"]
    import enrich_protein
    m.update(enrich_protein.method())


def check_quotes():
    def key(t):
        return re.sub(r"[\W_]", "", t.lower())
    pages = [key(p) for p in open(RAW / "pending_sources" / "sicilia_nta_rev3.txt", encoding="utf-8", errors="replace").read().split("\f")]
    gi = {}
    for f in (RAW / "gi_specifications").glob("[0-9]*.json"):
        d = load_json(f)
        gi[d["page"]] = " ".join(key(x["text"] or "") for x in d["docs"])
    bad = tot = 0
    for iid, recs in CFG["harvest_evidence"].items():
        for r in recs:
            tot += 1
            text = pages[int(r["url"].rsplit("=", 1)[1]) - 1] if r["source"] == "regione_sicilia_dpi" else gi.get(r["url"], "")
            if not all(key(q) in text for q in r["quote"].split(" [...] ")):
                bad += 1
                print("quote not found:", iid, r["designation"])
    print(f"quotes checked: {tot}, not found: {bad}")
    sys.exit(1 if bad else 0)


def main():
    if "--check-quotes" in sys.argv:
        check_quotes()
    write = "--write" in sys.argv
    db = load_json(DATA / "database.json")
    items = {i["id"]: i for i in db["items"]}
    calendar(items)
    evidence(items)
    season(items)
    dried(items, db["metadata"])
    chard(items, write)
    beta_carotene(items)
    crosscheck(items)
    larn(db)
    for it in items.values():
        finalize_completeness(it)
    print("\n".join(LOG))
    print(f"changes: {len(LOG)}")
    if write:
        save_json(DATA / "database.json", db)
    else:
        print("dry run: nothing written (use --write)")


if __name__ == "__main__":
    main()
