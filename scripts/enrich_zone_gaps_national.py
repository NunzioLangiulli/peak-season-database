"""Fills EUFIC climate zones still empty after enrich_zone_gaps.py with national seasonal calendars
(config/national_calendars_curated.json, user decision of 2026-12-10).

- continental: Verbraucherzentrale seasonal calendar (Germany), open-field months only
  (raw: data/raw/national_calendars/germany_vz/vz_parsed_raw.json, parsed from the vector PDF);
- atlantic: Interfel seasons calendar (France), 'Cœur de saison' and 'De saison' months
  (raw: data/raw/national_calendars/france_interfel/interfel_calendars.json);
- mediterranean: sowing/harvesting calendar of the Spanish Ministry of Agriculture (MAPA, 2014-2016), months with at least
  5% of the national harvest; crops split in two rows are weighted by tonnes
  (raw: data/raw/national_calendars/spain_mapa/spain_national.json, read from the official xlsx files);
- mountain: Bio Suisse seasonal calendar (Switzerland), months at least half covered by the bar, read from the vector PDF
  in local_sources/.
For produce eaten dried (apply_storage_state.DRY) the months outside the harvest are from_storage (owner's decision of
2026-12-29).
Only the cells listed in the config, only when empty: EUFIC data are never overwritten. Idempotent.
Provenance in seasonality.eufic_zone_sources; the stale estimate for the filled zone is removed
(estimate_zone_gaps.py, run afterwards, recomputes the others).
Usage:  python scripts/enrich_zone_gaps_national.py   (after enrich_zone_gaps.py, before estimate_zone_gaps.py)
"""
from apply_storage_state import DRY
from common import CONFIG, DATA, LOCAL_SOURCES, RAW, finalize_completeness, load_json, mark_enriched, save_json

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


def mapa_months(raw, rows):
    tot = sum(raw[r]["harvest_t"] for r in rows)
    share = [sum(raw[r]["harvest_t"] * raw[r]["harvest_pct"][m] for r in rows) / tot for m in range(12)]
    return {m + 1 for m in range(12) if share[m] >= 5}


def biosuisse_rows(path):
    """Row label -> months, from the bars of the vector PDF (month columns start at x = 171.5, 32.95 pt wide)."""
    import pymupdf
    x0, w, out = 171.5, 32.95, {}
    with pymupdf.open(path) as pdf:
        for page in pdf:
            bars = [d["rect"] for d in page.get_drawings() if d.get("fill") and all(abs(a - b) < 0.02 for a, b in zip(d["fill"], (0.9, 0.92, 0.7)))]
            for b in page.get_text("dict")["blocks"]:
                for ln in b.get("lines", []):
                    x, y0, _, y1 = ln["bbox"]
                    text, mid = "".join(sp["text"] for sp in ln["spans"]).strip(), (y0 + y1) / 2
                    row = [r for r in bars if r.y0 <= mid <= r.y1 and r.width > 5]
                    if x > x0 or not text or not row:
                        continue
                    cover = [sum(max(0, min(r.x1, x0 + w * (m + 1)) - max(r.x0, x0 + w * m)) for r in row) / w for m in range(12)]
                    out.setdefault(text, set()).update(m + 1 for m in range(12) if cover[m] >= 0.45)
    return out


def biosuisse_months(rows, label):
    if not rows.get(label):
        raise SystemExit(f"Bio Suisse row not found: {label}")
    return rows[label]


def main():
    root = RAW / "national_calendars"
    readers = {
        "verbraucherzentrale_saisonkalender": (load_json(root / "germany_vz" / "vz_parsed_raw.json"), vz_months),
        "interfel_calendrier": (load_json(root / "france_interfel" / "interfel_calendars.json"), interfel_months),
        "mapa_calendario": (load_json(root / "spain_mapa" / "spain_national.json"), mapa_months),
        "biosuisse": (biosuisse_rows(next(LOCAL_SOURCES.glob("BioSuisse-calendariostagionale-*.pdf"))), biosuisse_months),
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
            off = "from_storage" if iid in DRY and key in ("mapa_calendario", "biosuisse") else "out_of_season"
            z[zone] = ["in_season" if m + 1 in months else off for m in range(12)]
            src[zone] = {"source": key, "url": meta["url"], "entry": entry if isinstance(entry, str) else ", ".join(entry), "note": meta["note"]}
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
