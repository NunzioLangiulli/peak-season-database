"""Cross-check of the database against two European reference calendars (config/eu_reference_calendars_curated.json).

- European Commission fruit and vegetables calendar: produce harvested by season in three climate zones. For every
  listed product the EUFIC months of the matching zone are checked (at least one month of that season in season).
  Result in data_completeness.notes; the zone descriptions (where, climate) go to
  metadata.eufic_climatic_zones_legend.<zone>.eu_commission_description.
- USDA FAS EU crop calendar: EU averages for winter wheat and winter barley compared with the Italian growing calendar.
  Result in data_completeness.notes.
- JRC AGRI4CAST crop calendars (Italy row, read from the PDFs): national check of rice and wheat. Notes only.
- EFSA/WUR curated phenology observations (Zenodo 17658924): observed sowing (BBCH 00) and harvest (BBCH 99) dates in
  Italy by macro-area. Empty calendar cells of the crops marked fill_null_cells are filled with the observed months
  (rule in the config); every other cell is only compared. Result in data_completeness.notes.
Apart from those empty cells no data value is changed. Idempotent (each note is rewritten on every run).
Usage:  python scripts/verify_eu_reference_calendars.py   (before build_source_registry.py)
"""
import collections
import json
import re
import sqlite3

from common import CONFIG, DATA, finalize_completeness, load_json, save_json


def _in_ring(x, y, ring):
    inside, j = False, len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i]
        xj, yj = ring[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


def efsa_months(cfg):
    """{(efsa_crop, stage, macro_area): Counter(month)} for observations inside Italian NUTS 2 regions."""
    geo = json.loads((DATA / "raw" / "gisco_nuts" / "NUTS_RG_10M_2021_4326_LEVL_2.geojson").read_text(encoding="utf-8"))
    polys = []
    for f in geo["features"]:
        if f["properties"]["CNTR_CODE"] == "IT":
            g = f["geometry"]
            polys.append((f["properties"]["NUTS_ID"], g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]))

    def macro(lon, lat):
        for nid, ps in polys:
            for p in ps:
                if _in_ring(lon, lat, p[0]) and not any(_in_ring(lon, lat, h) for h in p[1:]):
                    return "nord" if nid[:3] in ("ITC", "ITH") else ("centro" if nid[:3] == "ITI" or nid == "ITF1" else "sud_isole")
        return None

    crops = tuple(c["efsa_crop"] for c in cfg["crops"].values())
    db = sqlite3.connect(f"file:{DATA / 'raw' / 'efsa_bbch_zenodo' / 'EFSA_CURATED_DATA_v20250616-without-PEP725.db'}?mode=ro", uri=True)
    q = ("select CropTypeCode, PhenoStageCode, ObservationDate, Longitude, Latitude from OBSERVATIONS where PhenoStageCode in ('00','99') "
         "and Latitude between 35.4 and 47.2 and Longitude between 6.5 and 18.6 and CropTypeCode in (%s)" % ",".join("?" * len(crops)))
    out, cache = collections.defaultdict(collections.Counter), {}
    for crop, st, d, lon, lat in db.execute(q, crops):
        k = (round(lon, 4), round(lat, 4))
        if k not in cache:
            cache[k] = macro(lon, lat)
        if cache[k]:
            out[(crop, st, cache[k])][int(d[5:7])] += 1
    return out

ACTIVE = ("in_season", "peak_season", "primizie", "end_of_season", "from_storage")
SEASON_IT = {"spring": "primavera", "summer": "estate", "autumn": "autunno", "winter": "inverno"}
ZONE_IT = {"mediterranean": "mediterranea", "continental": "continentale", "atlantic": "atlantica"}
MIT = ["gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set", "ott", "nov", "dic"]
EC_MARK = "Controllo con il calendario della Commissione europea:"
US_MARK = "Controllo con il calendario colturale UE dell'USDA:"
JRC_MARK = "Controllo con il calendario colturale del JRC (Italia):"
EFSA_MARK = "Controllo con le osservazioni in campo EFSA/C2D2:"
ZONES = (("nord", "Nord"), ("centro", "Centro"), ("sud_isole", "Sud e Isole"))


def months(ms):
    return ", ".join(MIT[m - 1] for m in ms)


def set_note(dc, mark, text):
    """Replace (or add) the block that starts with mark; every block ends with its source URL in parentheses."""
    notes = re.sub(re.escape(mark) + r".*?\(https?://[^)\s]+\)", "", dc.get("notes") or "").strip()
    if text:
        notes = (notes + " " + mark + " " + text).strip()
    dc["notes"] = re.sub(r"\s{2,}", " ", notes)


def main():
    cfg = load_json(CONFIG / "eu_reference_calendars_curated.json")
    db = load_json(DATA / "database.json")
    items = {i["id"]: i for i in db["items"]}
    seasons = cfg["seasons"]
    ec_url = cfg["sources"]["eu_commission_fv_calendar"]["url"]

    # zone descriptions (metadata)
    legend = db["metadata"]["eufic_climatic_zones_legend"]
    for z, zc in cfg["ec_zones"].items():
        legend[z]["eu_commission_description"] = {
            "source": "eu_commission_fv_calendar", "ec_zone_name": zc["ec_name"],
            "approximate_match": z != "mediterranean",
            "where": {"it": zc["where"][0], "en": zc["where"][1]},
            "climate": {"it": zc["climate"][0], "en": zc["climate"][1]},
            "match_label": {"it": zc["match_label"][0], "en": zc["match_label"][1]} if zc.get("match_label") else None}

    # per product: EC listings vs EUFIC months
    found = {}
    for z, zc in cfg["ec_zones"].items():
        for grp in ("fruit", "veg"):
            for s, txt in zc[grp].items():
                for w in txt.split(","):
                    iid = cfg["ec_names_to_ids"].get(w.strip().lower())
                    if iid:
                        found.setdefault(iid, []).append((z, s))
    stats = {"agree": 0, "conflict": 0, "no_eufic": 0}
    fill = cfg["season_fill"]
    filled_zones = []
    for iid, it in items.items():
        dc = it["data_completeness"]
        if iid not in found:
            set_note(dc, EC_MARK, None)
            continue
        ok, bad, nod = [], [], []
        zones = it["seasonality"].setdefault("eufic_climatic_zones", {})
        for z in {z for z, _ in found[iid]}:                # user rule: EUFIC missing -> Commission, season -> its months
            key = f"{iid}.{z}"
            if zones.get(z) is None or key in fill["filled_zones"]:
                ms = {mo for zz, s in found[iid] if zz == z for mo in seasons[s]}
                zones[z] = ["in_season" if mo in ms else "out_of_season" for mo in range(1, 13)]
                it["seasonality"].setdefault("eufic_zone_sources", {})[z] = {
                    "source": "eu_commission_fv_calendar", "url": "https://agriculture.ec.europa.eu/farming/crops/fruit-and-vegetables/calendar_en"}
                ((it["seasonality"].get("estimates") or {}).get("eufic_climatic_zones") or {}).pop(z, None)   # stale estimate
                if key not in fill["filled_zones"]:
                    fill["filled_zones"].append(key)
                filled_zones.append(key)
        for z, s in sorted(set(found[iid])):
            m = zones.get(z)
            lab = f"{SEASON_IT[s]} in zona {ZONE_IT[z]}"
            if f"{iid}.{z}" in fill["filled_zones"]:
                nod.append(lab)
            elif any(m[mo - 1] in ACTIVE for mo in seasons[s]):
                ok.append(lab)
            else:
                bad.append(lab)
        stats["agree"] += len(ok)
        stats["conflict"] += len(bad)
        stats["no_eufic"] += len(nod)
        parts = []
        if ok:
            parts.append("Coerente con EUFIC per " + "; ".join(ok) + ".")
        if bad:
            parts.append("La Commissione indica il prodotto raccolto in " + "; ".join(bad)
                         + ", mentre EUFIC lo dà fuori stagione in quei mesi (conflitto documentato, vale EUFIC).")
        if nod:
            parts.append("La Commissione lo indica in " + "; ".join(nod) + ", dove EUFIC non ha dati: mesi presi dalla Commissione, "
                         "con i mesi tipici della stagione (regola metadata.seasonality_source_rules).")
            sea = it["seasonality"]
            dn = sea.get("derivation_notes") or {"it": "", "en": ""}
            zit = ", ".join(sorted({ZONE_IT[k.split('.')[1]] for k in fill["filled_zones"] if k.startswith(iid + ".")}))
            zen = ", ".join(sorted({k.split('.')[1].capitalize() for k in fill["filled_zones"] if k.startswith(iid + ".")}))
            it_txt = f"Zona {zit}: EUFIC non ha dati; mesi dal calendario della Commissione europea, che indica solo la stagione (mesi tipici della stagione)."
            en_txt = f"{zen} zone: no EUFIC data; months from the European Commission calendar, which gives only the season (typical months of the season)."
            def strip_old(t, mark):
                return re.sub(r"\s*[^.]*" + mark + r"[^.]*\.", "", t or "").strip()
            sea["derivation_notes"] = {"it": (strip_old(dn.get("it"), "EUFIC non ha dati") + " " + it_txt).strip(),
                                       "en": (strip_old(dn.get("en"), "no EUFIC data") + " " + en_txt).strip()}
            finalize_completeness(it)
        set_note(dc, EC_MARK, " ".join(parts) + f" ({ec_url})")

    db["metadata"]["seasonality_source_rules"] = {
        "it": "Se una fonte non ha il dato per una zona si usa l'altra fonte disponibile; se quella fonte indica solo la stagione si usano i mesi tipici della stagione (primavera marzo-maggio, estate giugno-agosto, autunno settembre-novembre, inverno dicembre-febbraio). Nei conflitti tra fonti vale EUFIC.",
        "en": "If a source has no data for a zone, the other available source is used; if that source gives only the season, the typical months of the season are used (spring March-May, summer June-August, autumn September-November, winter December-February). In conflicts between sources EUFIC is used."}

    # USDA EU averages vs Italian growing calendar
    us = cfg["usda_eu_calendar"]
    for iid, chk in us["checks"].items():
        it = items[iid]
        cal = it["agricultural_calendar_italy"]
        parts = []
        for z, zi in (("nord", "Nord"), ("centro", "Centro"), ("sud_isole", "Sud e Isole")):
            zc = cal.get(z) or {}
            sow, har = zc.get("sowing_or_transplant_months"), zc.get("harvest_months")
            if sow:
                parts.append(f"semina {zi} ({months(sow)}) " + ("dentro" if set(sow) <= set(chk["plant"]) else "non del tutto dentro")
                             + " la media UE")
            if har:
                parts.append(f"raccolta {zi} ({months(har)}) " + ("dentro" if set(har) <= set(chk["harvest"]) else "non del tutto dentro")
                             + " la media UE")
        head = (f"{chk['usda_crop']} nell'UE: semina {months(chk['plant'])}, raccolta {months(chk['harvest'])} (media europea, solo confronto). ")
        set_note(it["data_completeness"], US_MARK, head + (("; ".join(parts) + ".")[:1].upper() + ("; ".join(parts) + ".")[1:] if parts else "Nessun mese italiano da confrontare.")
                 + f" ({us['image_urls'][0 if 'Spring' in chk['usda_crop'] else 1]})")

    # JRC crop calendars, Italy row (national check)
    jrc = cfg["jrc_calendar_italy"]["checks"]
    jrc_url = cfg["sources"]["jrc_agri4cast_crop_calendars"]["url"]
    for iid, chk in jrc.items():
        cal = items[iid]["agricultural_calendar_italy"]
        parts = []
        for z, zi in ZONES:
            zc = cal.get(z) or {}
            for lab, key, ref in (("semina", "sowing_or_transplant_months", chk["plant"]), ("raccolta", "harvest_months", chk["harvest"])):
                if zc.get(key):
                    parts.append(f"{lab} {zi} ({months(zc[key])}) " + ("dentro" if set(zc[key]) <= set(ref) else "non del tutto dentro")
                                 + " il calendario JRC")
        txt = f"semina {months(chk['plant'])}, raccolta {months(chk['harvest'])}" + (" (grano tenero e duro insieme). " if "wheat" in iid else ". ")
        txt += ("; ".join(parts)[:1].upper() + "; ".join(parts)[1:] + ".") if parts else "Nessun mese italiano da confrontare."
        set_note(items[iid]["data_completeness"], JRC_MARK, txt[:1].upper() + txt[1:] + f" ({jrc_url})")

    # EFSA observed dates
    ef = cfg["efsa_observations"]
    obs = efsa_months(ef)
    ef_url = cfg["sources"]["efsa_crop_phenology"]["url"]
    filled = []
    for iid, c in ef["crops"].items():
        it = items[iid]
        cal = it["agricultural_calendar_italy"]
        parts = []
        for z, zi in ZONES:
            zc = cal[z]
            for st, lab, keys in (("00", "semina", ("direct_sowing_months", "sowing_or_transplant_months")), ("99", "raccolta", ("harvest_months",))):
                cnt = obs.get((c["efsa_crop"], st, z), collections.Counter())
                n = sum(cnt.values())
                if n < ef["min_obs"]:
                    parts.append(f"{lab} {zi}: osservazioni insufficienti ({n})")
                    continue
                ms = sorted(m for m, k in cnt.items() if 100 * k / n >= ef["min_share_pct"])
                cur = zc.get(keys[-1])
                cell = f"{iid}.{z}.{st}"
                if (not cur or cell in ef.get("filled_cells", [])) and c["fill_null_cells"]:
                    for k in keys:
                        zc[k] = ms
                    filled.append(f"{iid}.{z}.{lab}")
                    parts.append(f"{lab} {zi} ricavata dalle osservazioni: {months(ms)} (n={n})")
                elif cur:
                    parts.append(f"{lab} {zi} osservata {months(ms)} (n={n}), " + ("dentro" if set(ms) <= set(cur) else "non del tutto dentro")
                                 + f" i mesi del database ({months(cur)})")
        parts = [parts[0][:1].upper() + parts[0][1:]] + parts[1:] if parts else parts
        txt = (f"{c['label'][0]}, date osservate in prove di campo in Italia (BBCH 00 semina, 99 raccolta), mese contato se ha almeno il "
               f"{ef['min_share_pct']}% delle osservazioni e con almeno {ef['min_obs']} osservazioni per macro-area. " + "; ".join(parts) + ".")
        set_note(it["data_completeness"], EFSA_MARK, txt[:1].upper() + txt[1:] + f" ({ef_url})")
        finalize_completeness(it)

    save_json(DATA / "database.json", db)
    cpath = CONFIG / "eu_reference_calendars_curated.json"
    cpath.write_text(json.dumps({k: v for k, v in cfg.items()}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("EFSA cells filled:", filled, "| zones filled from the Commission:", filled_zones)
    print("EC calendar:", stats, "| products checked:", len(found), "| USDA checks:", len(us["checks"]))


if __name__ == "__main__":
    main()
