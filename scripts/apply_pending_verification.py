"""Resolves the draft values still pending verification (2026-12-07), from config/pending_verification_curated.json.

- Garden calendar (agricultural_calendar_italy) of fruit, herbs and cereals: months and agronomic parameters from the
  sources read by hand (Orto da Coltivare sheets, regional integrated production rules of Sicily and Emilia-Romagna,
  PDO/PGI specifications, Slow Food). 'national' applies to all three macro-areas, 'by_area' replaces one key in one
  macro-area; a key with no source stays empty. The draft zone notes are no longer used (the app draws the chart).
- Mushrooms: garden calendar not applicable (indoor cultivation or wild harvest).
- Fruit trees and shrubs: sowing depth not applicable (planted as nursery plants).
- Moon phase: not applicable for every product (traditional practice with no scientific basis, decision of
  2026-12-07); the sentence about it is removed from the growing notes.
- Italian seasonality of oregano, porcini and oyster mushroom; single postharvest and botany values.
- Every value still pending after this step goes to data/draft_legacy_values.json and the field becomes empty
  (missing): no draft value is left unverified.
Draft values that differ from the source are recorded as discrepancies. Verbatim quotes go only to the internal notes.
Idempotent. Usage:  python scripts/apply_pending_verification.py   (after apply_compat_groups.py)
"""
import re

from common import CONFIG, DATA, add_discrepancy, finalize_completeness, load_json, mark_enriched, save_json
from enrich_chilling import set_na

A = "agricultural_calendar_italy"
ZONES = ("nord", "centro", "sud_isole")
ZKEYS = {"seed": "seedbed_sowing_months", "direct": "direct_sowing_months", "transplant": "transplant_months",
         "harvest": "harvest_months"}
ZLEAVES = ("sowing_or_transplant_months", "harvest_months", "seedbed_sowing_months", "direct_sowing_months",
           "transplant_months", "cultivation_notes")
O, P, S, E = "out_of_season", "primizie", "in_season", "end_of_season"
MOON_IT = re.compile(r";?\s*ODC indica la semina con luna (crescente|calante) \(pratica tradizionale\)")
MOON_EN = re.compile(r";?\s*ODC suggests sowing with a (waxing|waning) moon \(traditional practice\)")
LEGACY_NOTE = "Valori della bozza non confermati da nessuna fonte (verifica del 2026-12-07), spostati in draft_legacy_values.json:"


def sun(score):
    if score is None:
        return None
    return "molto_soleggiato" if score >= 5 else "soleggiato" if score >= 3 else "anche_mezzombra"


def get(obj, path):
    for k in path.split("."):
        if not isinstance(obj, dict):
            return None
        obj = obj.get(k)
    return obj


def put(obj, path, val):
    ks = path.split(".")
    for k in ks[:-1]:
        if obj.get(k) is None:
            obj[k] = {}
        obj = obj[k]
    obj[ks[-1]] = val


def rng(a, b, unit="cm"):
    return f"{a}-{b} {unit}" if b and b != a else f"{a} {unit}"


def general_note(ag, extra):
    it, en = [], []
    if ag.get("depth") is not None:
        it.append(f"profondità di semina {rng(ag['depth'], ag.get('depth_max'))}")
        en.append(f"sowing depth {rng(ag['depth'], ag.get('depth_max'))}")
    if ag.get("rows") is not None and ag.get("plants") is not None:
        r, p = rng(ag["rows"], ag.get("rows_max")), rng(ag["plants"], ag.get("plants_max"))
        it.append(f"distanze {r} tra le file e {p} sulla fila")
        en.append(f"spacing {r} between rows and {p} within the row")
    s = {"molto_soleggiato": ("pieno sole", "full sun"), "soleggiato": ("posizione soleggiata", "sunny position"),
         "anche_mezzombra": ("anche a mezz'ombra", "also partial shade")}.get(sun(ag.get("sun")))
    if s:
        it.append(s[0])
        en.append(s[1])
    parts_it = [("; ".join(it)) + "."] if it else []
    parts_en = [("; ".join(en)) + "."] if en else []
    for x in extra:
        parts_it.append(x[0])
        parts_en.append(x[1])
    if not parts_it:
        return None
    cap = lambda t: t[:1].upper() + t[1:]   # noqa: E731
    return {"it": cap(" ".join(parts_it)), "en": cap(" ".join(parts_en))}


def main():
    cfg = load_json(CONFIG / "pending_verification_curated.json")
    db = load_json(DATA / "database.json")
    legacy = load_json(DATA / "draft_legacy_values.json")
    trees = set(cfg["trees_no_sowing_depth"])
    stats = {"calendar": 0, "mushroom_na": 0, "seasonality": 0, "values": 0, "retired": 0, "discrepancies": 0, "moon_removed": 0}

    for it in db["items"]:
        iid, dc = it["id"], it["data_completeness"]
        cal = it[A]
        pend = set(dc.get("fields_pending_verification", []))
        enr, quotes = [], []
        leg = {}

        def retire(path):
            v = get(it, path)
            if v not in (None, [], {}):
                leg[path] = v

        # --- moon phase: never shown (all products)
        ap = cal.get("agronomic_params")
        if isinstance(ap, dict):
            if ap.get("lunar_phase_advice") is not None:
                leg[f"{A}.agronomic_params.lunar_phase_advice"] = ap["lunar_phase_advice"]
                ap["lunar_phase_advice"] = None
                stats["moon_removed"] += 1
            set_na(it, [f"{A}.agronomic_params.lunar_phase_advice"])
        n = cal.get("cultivation_notes")
        if isinstance(n, dict) and n.get("it"):
            new = {"it": MOON_IT.sub("", n["it"]).strip(), "en": MOON_EN.sub("", n.get("en") or "").strip()}
            if new != n:
                for k in new:
                    if new[k] and not new[k].endswith("."):
                        new[k] += "."
                    new[k] = new[k].replace("..", ".")
                cal["cultivation_notes"] = new if new["it"] not in ("", ".") else None

        # --- mushrooms: garden calendar not applicable
        if it["category"] == "funghi":
            for p in sorted(pend):
                if p.startswith(A):
                    retire(p)
            na = []
            for z in ZONES:
                cal[z] = {k: None for k in ZLEAVES}
                na += [f"{A}.{z}.{k}" for k in ZLEAVES]
            cal["agronomic_params"] = None
            cal["cultivation_notes"] = None
            set_na(it, na + [f"{A}.agronomic_params", f"{A}.cultivation_notes"])
            dc["fields_pending_verification"] = [p for p in dc.get("fields_pending_verification", []) if not p.startswith(A)]
            stats["mushroom_na"] += 1

        # --- garden calendar from the curated sources
        c = cfg["calendar"].get(iid)
        if c is not None and it["category"] != "funghi":
            for z in ZONES:                                   # the draft zone notes are no longer used
                p = f"{A}.{z}.cultivation_notes"
                if p in pend:
                    retire(p)
                if isinstance(cal.get(z), dict):
                    cal[z]["cultivation_notes"] = None
            if not c.get("keep_months"):
                for z in ZONES:
                    v = {k: c.get("national", {}).get(k) for k in ZKEYS}
                    v.update((c.get("by_area") or {}).get(z, {}))
                    zone = cal.get(z) or {}
                    new = {ZKEYS[k]: list(v[k]) if v.get(k) else None for k in ZKEYS}
                    sow = sorted({m for k in ("seed", "direct", "transplant") for m in (v.get(k) or [])})
                    new["sowing_or_transplant_months"] = sow or None
                    for key in ("sowing_or_transplant_months", "harvest_months"):
                        path = f"{A}.{z}.{key}"
                        old = zone.get(key)
                        if path in pend and old not in (None, []):
                            if new[key] is None:
                                leg[path] = old
                            elif sorted(old) != sorted(new[key]):
                                add_discrepancy(it, path, old, new[key], "fonti del calendario dell'orto (verifica 2026-12-07)")
                                stats["discrepancies"] += 1
                    new["cultivation_notes"] = None
                    cal[z] = new
                    enr += [f"{A}.{z}.{ZKEYS[k]}" for k in ZKEYS if v.get(k)]
                    if sow:
                        enr.append(f"{A}.{z}.sowing_or_transplant_months")
                # agronomic parameters
                ag = c.get("agronomic") or {}
                old = cal.get("agronomic_params") or {}
                newp = {"sowing_depth_cm": ag.get("depth"),
                        "plant_spacing_cm": ({"between_rows": ag["rows"], "between_plants": ag["plants"]}
                                             if ag.get("rows") is not None and ag.get("plants") is not None else None),
                        "sun_exposure": sun(ag.get("sun")), "lunar_phase_advice": None}
                for key in ("sowing_depth_cm", "plant_spacing_cm", "sun_exposure"):
                    o = old.get(key)
                    for path in [p for p in pend if p == f"{A}.agronomic_params.{key}" or p.startswith(f"{A}.agronomic_params.{key}.")]:
                        if newp[key] is None and get(it, path) is not None:
                            leg[path] = get(it, path)
                    if o not in (None, {}) and newp[key] is not None and o != newp[key] and any(p.startswith(f"{A}.agronomic_params.{key}") for p in pend):
                        add_discrepancy(it, f"{A}.agronomic_params.{key}", o, newp[key], "fonti del calendario dell'orto (verifica 2026-12-07)")
                        stats["discrepancies"] += 1
                cal["agronomic_params"] = newp
                enr += [f"{A}.agronomic_params.{k}" for k in ("sowing_depth_cm", "plant_spacing_cm", "sun_exposure") if newp[k] is not None]
                if iid in trees:
                    set_na(it, [f"{A}.agronomic_params.sowing_depth_cm"])
                extra = [tuple(c["approx"])] if c.get("approx") else []
                extra += [tuple(c["note"])] if c.get("note") else []
                g = general_note(ag, extra)
                cal["cultivation_notes"] = g
                if g:
                    enr.append(f"{A}.cultivation_notes")
                urls = it["sources_by_topic"].setdefault("agricultural_calendar_urls", [])
                for key, url, q in c.get("refs", []):
                    quotes.append(f"Calendario dell'orto, citazione ({cfg['sources'][key]['name']}): \"{q}\"")
                    if key == "ortodacoltivare" and url not in urls:
                        urls.append(url)
                stats["calendar"] += 1
            # any calendar path still pending -> legacy
            for p in sorted(pend):
                if p.startswith(A) and p not in enr and get(it, p) not in (None, []):
                    if not any(p.startswith(e + ".") or p == e for e in enr):
                        leg.setdefault(p, get(it, p))

        # --- Italian seasonality
        s = cfg["seasonality"].get(iid)
        if s:
            m = [O] * 12
            for k, st in (("S", S), ("p", P), ("f", E)):
                for mo in s.get(k, []):
                    m[mo - 1] = st
            sea = it["seasonality"]
            for z in ZONES:
                if f"seasonality.italy_macro_areas.{z}" in pend and sea["italy_macro_areas"].get(z) not in (None, m):
                    leg[f"seasonality.italy_macro_areas.{z}"] = sea["italy_macro_areas"][z]
            sea["italy_macro_areas"] = {z: list(m) for z in ZONES}
            sea["italy_national"] = list(m)
            # Mediterranean zone derived from the South (enrich_zone_gaps.py): follows the new South calendar
            if (sea.get("eufic_zone_sources") or {}).get("mediterranean", {}).get("source") == "derived_italy_sud_isole":
                sea["eufic_climatic_zones"]["mediterranean"] = list(m)
            sea["italy_source"] = {"source": s["source"], "url": s["url"]}
            nm = cfg["sources"][s["source"]]["name"]
            rit = f" Resa: {s['rule'][0]}." if s.get("rule") else ""
            ren = f" Rendering: {s['rule'][1]}." if s.get("rule") else ""
            sea["derivation_notes"] = {"it": f"Fonte: {nm} (periodo di raccolta).{rit} Calendario unico applicato alle tre macro-aree; nessun picco (una sola fonte).",
                                       "en": f"Source: {nm} (harvest period).{ren} One calendar applied to all three macro-areas; no peak (single source)."}
            quotes.append(f"Stagionalità italiana, citazione da {nm}: \"{s['quote']}\"")
            enr += ["seasonality.italy_macro_areas", "seasonality.italy_national"]
            stats["seasonality"] += 1

        # --- single values (postharvest, botany)
        for v in cfg["values"].get(iid, []):
            path, val = v["path"], v["value"]
            old = get(it, path)
            if old is not None and old != val:
                add_discrepancy(it, path, old, val, cfg["sources"][v["source"]]["name"])
                stats["discrepancies"] += 1
            put(it, path, val)
            enr.append(path)
            if v.get("basis"):
                sl = it["ripening_and_storage"]["postharvest_physiology"]["estimated_shelf_life_days"]
                b = sl.get("basis") or {"it": "", "en": ""}
                if v["basis"][0] not in b["it"]:
                    sl["basis"] = {"it": (b["it"] + " " + v["basis"][0]).strip(), "en": (b["en"] + " " + v["basis"][1]).strip()}
            quotes.append(f"Citazione ({cfg['sources'][v['source']]['name']}, {v['url']}): \"{v['quote']}\"")
            stats["values"] += 1

        mark_enriched(it, enr)

        # --- everything still pending: draft value without a source -> legacy, field empty
        for p in sorted(dc.get("fields_pending_verification", [])):
            leg.setdefault(p, get(it, p))
            if p.endswith("chilling_injury.susceptible"):     # the generated symptom text depends on it
                sp = p.rsplit(".", 1)[0] + ".symptoms"
                if get(it, sp) is not None:
                    leg.setdefault(sp, get(it, sp))
        for p in leg:
            if get(it, p) is not None and not any(p == e or p.startswith(e + ".") for e in enr):
                put(it, p, None)
        # range objects left with only empty leaves become null ({min: None, max: None})
        for p in list(leg):
            parent = p.rsplit(".", 1)[0]
            o = get(it, parent)
            if (parent.endswith(("optimal_temperature_c", "optimal_humidity_percent", "plant_spacing_cm"))
                    and isinstance(o, dict) and all(x is None for x in o.values())):
                put(it, parent, None)
        dc["fields_pending_verification"] = []
        leg = {p: v for p, v in leg.items() if v not in (None, [], {})}
        if leg:
            li = legacy["items"].setdefault(iid, {})
            li.update(leg)
            stats["retired"] += len(leg)
            note = f"{LEGACY_NOTE} {', '.join(sorted(leg))}."
            if LEGACY_NOTE in dc["notes"]:
                dc["notes"] = re.sub(re.escape(LEGACY_NOTE) + r"[^.]*\.", note, dc["notes"])
            else:
                dc["notes"] = (dc["notes"] + " " + note).strip()
        for q in quotes:
            if q not in dc["notes"]:
                dc["notes"] = (dc["notes"] + " " + q).strip()
        finalize_completeness(it)

    save_json(DATA / "database.json", db)
    save_json(DATA / "draft_legacy_values.json", legacy)
    left = sum(len(i["data_completeness"].get("fields_pending_verification", [])) for i in db["items"])
    print(stats, "| still pending:", left)


if __name__ == "__main__":
    main()
