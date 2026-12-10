"""Fills EUFIC climate zones still empty after enrich_zone_gaps.py with national seasonal calendars
(config/national_calendars_curated.json, user decision of 2026-12-10).

- continental: Verbraucherzentrale seasonal calendar (Germany), open-field months only
  (raw: data/raw/national_calendars/germany_vz/vz_parsed_raw.json, parsed from the vector PDF);
- atlantic: Interfel seasons calendar (France), 'Cœur de saison' and 'De saison' months
  (raw: data/raw/national_calendars/france_interfel/interfel_calendars.json).
Only the cells listed in the config, only when empty: EUFIC data are never overwritten. Idempotent.
Provenance in seasonality.eufic_zone_sources; the stale estimate for the filled zone is removed
(estimate_zone_gaps.py, run afterwards, recomputes the others).
Usage:  python scripts/enrich_zone_gaps_national.py   (after enrich_zone_gaps.py, before estimate_zone_gaps.py)
"""
from common import CONFIG, DATA, RAW, finalize_completeness, load_json, mark_enriched, save_json

CFG = load_json(CONFIG / "national_calendars_curated.json")


def vz_months(raw, label):
    keys = [k for k in raw if k.endswith(label) or f":{label} " in k or k.endswith(" " + label)]
    if len(keys) != 1:
        raise SystemExit(f"Verbraucherzentrale row not unique for {label!r}: {keys}")
    return {int(m) for m, kinds in raw[keys[0]].items() if "field" in kinds}


def interfel_months(raw, key):
    cls = raw["items"][key]["months"]
    if not cls or all(c == "pas-de-dispo" for c in cls):
        raise SystemExit(f"Interfel sheet without calendar: {key}")
    return {i + 1 for i, c in enumerate(cls) if c in ("coeur-de-saison", "de-saison")}


def main():
    root = RAW / "national_calendars"
    readers = {
        "verbraucherzentrale_saisonkalender": (load_json(root / "germany_vz" / "vz_parsed_raw.json"), vz_months),
        "interfel_calendrier": (load_json(root / "france_interfel" / "interfel_calendars.json"), interfel_months),
    }
    db = load_json(DATA / "database.json")
    items = {i["id"]: i for i in db["items"]}
    stats = {"filled": 0, "already_filled": 0}
    for key, fills in CFG["fills"].items():
        meta = CFG["sources"][key]
        raw, reader = readers[key]
        zone = meta["zone"]
        for iid, entry in fills.items():
            it = items[iid]
            s = it["seasonality"]
            z = s["eufic_climatic_zones"]
            src = s.setdefault("eufic_zone_sources", {})
            if z.get(zone) is not None and (src.get(zone) or {}).get("source") != key:
                stats["already_filled"] += 1
                continue
            months = reader(raw, entry)
            z[zone] = ["in_season" if m + 1 in months else "out_of_season" for m in range(12)]
            src[zone] = {"source": key, "url": meta["url"], "entry": entry, "note": meta["note"]}
            est = s.get("estimates") or {}
            (est.get("eufic_climatic_zones") or {}).pop(zone, None)
            if est.get("not_grown") and zone in est["not_grown"]:
                est["not_grown"].remove(zone)
            mark_enriched(it, [f"seasonality.eufic_climatic_zones.{zone}"])
            finalize_completeness(it)
            stats["filled"] += 1
    save_json(DATA / "database.json", db)
    print(stats)


if __name__ == "__main__":
    main()
