"""Where each product is grown in Italy, from ISTAT regional crop statistics (config/production_italy_curated.json).

Reads data/raw/istat_coltivazioni/DCSP_COLTIVAZIONI_1_2024-2026.csv (ISTAT SDMX export, see the config for the URL),
sums the mapped ISTAT crop codes per region for the configured year and writes item.production_italy:
national total (tonnes), share by macro-area (nord / centro / sud_isole, Abruzzo in centro) and by region, top 3 regions.
Shares are computed on the sum of the regional values. Products without an ISTAT code get null (listed in data_completeness.missing_fields).
Also writes metadata.italy_regions_legend (region names IT/EN and macro-area). Idempotent.
Usage:  python scripts/build_production_italy.py   (before build_source_registry.py)
"""
import csv
from collections import defaultdict

from common import CONFIG, DATA, finalize_completeness, load_json, save_json

RAW = DATA / "raw" / "istat_coltivazioni" / "DCSP_COLTIVAZIONI_1_2024-2026.csv"
JRC = DATA / "raw" / "eu_jrc_agri4cast" / "crop_stats_2025" / "AllCrops_subnstats_2025.csv"
JRC_MARK = "Controllo con le statistiche regionali JRC AGRI4CAST:"
JRC_URL = "https://agri4cast.jrc.ec.europa.eu/DataPortal/"
JRC_CHECK = {"grano_duro_durum_wheat": "Durum wheat", "orzo_barley": "Total barley"}   # cross-check only


def jrc_macro_shares():
    """Production share by macro-area in the latest JRC year (NUTS 2021 codes; Abruzzo ITF1 in centro)."""
    per = defaultdict(lambda: defaultdict(lambda: defaultdict(float)))
    with open(JRC, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if r["REGION"].startswith("IT") and len(r["REGION"]) == 5 and r["VARIABLE"] == "Production" and r["CROP_NAME"] in JRC_CHECK.values() and r["VALUE"]:
                c = r["REGION"]
                m = "nord" if c[:3] in ("ITC", "ITH") else ("centro" if c[:3] == "ITI" or c[:4] == "ITF1" else "sud_isole")
                per[r["CROP_NAME"]][r["YEAR"]][m] += float(r["VALUE"])
    out = {}
    for crop, years in per.items():
        y = max(years)
        tot = sum(years[y].values())
        out[crop] = (y, {k: round(100 * years[y].get(k, 0) / tot, 1) for k in ("nord", "centro", "sud_isole")})
    return out


def cap(t):
    return t[:1].upper() + t[1:]


def macro(code, table):
    return table.get(code) or table[code[:3]]


def main():
    cfg = load_json(CONFIG / "production_italy_curated.json")
    src = cfg["source"]
    regions = cfg["regions"]
    wanted = {c for v in cfg["items"].values() for c in v["codes"]}
    nat = defaultdict(float)
    reg = defaultdict(lambda: defaultdict(float))
    with open(RAW, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if (r["DATA_TYPE"] != src["measure"] or r["TIME_PERIOD"] != src["year"] or not r["OBS_VALUE"]
                    or r["TYPE_OF_CROP"] not in wanted):
                continue
            q = float(r["OBS_VALUE"]) / 10.0          # quintals -> tonnes
            if r["REF_AREA"] == "IT":
                nat[r["TYPE_OF_CROP"]] += q
            elif r["REF_AREA"] in regions:
                reg[r["TYPE_OF_CROP"]][r["REF_AREA"]] += q

    db = load_json(DATA / "database.json")
    db["metadata"]["italy_regions_legend"] = {
        "source": src["key"],
        "regions": {c: {"it": n[0], "en": n[1], "macro_area": macro(c, cfg["macro_area_of_region"])} for c, n in regions.items()}}
    stats = {"filled": 0, "null": 0, "no_data": []}
    for it in db["items"]:
        m = cfg["items"].get(it["id"])
        val = None
        if m:
            per = defaultdict(float)
            for c in m["codes"]:
                for rc, q in reg[c].items():
                    per[rc] += q
            tot = sum(per.values())
            if tot > 0:
                share = {rc: round(100 * q / tot, 1) for rc, q in sorted(per.items(), key=lambda x: -x[1]) if q > 0}
                mac = defaultdict(float)
                for rc, q in per.items():
                    mac[macro(rc, cfg["macro_area_of_region"])] += q
                top = list(share.items())[:3]
                comb = m.get("combined")
                val = {
                    "source": src["key"], "year": int(src["year"]),
                    "istat_crop_codes": m["codes"],
                    "istat_crop_label": {"it": cap(m["label"][0]), "en": cap(m["label"][1])},
                    "total_tonnes": round(sum(nat[c] for c in m["codes"]) or tot),
                    "macro_area_share_pct": {k: round(100 * mac.get(k, 0) / tot, 1) for k in ("nord", "centro", "sud_isole")},
                    "regions_share_pct": share,
                    "top_regions": [{"region": rc, "share_pct": s} for rc, s in top],
                    "combined_with": comb or []}
                if comb:
                    val["note"] = {"it": f"Dato ISTAT unico per {m['label'][0]}: le quote valgono per la produzione cumulativa di questi prodotti.",
                                   "en": f"Single ISTAT figure for {m['label'][1]}: the shares refer to the combined production of these products."}
            else:
                stats["no_data"].append(it["id"])
        it["production_italy"] = val
        finalize_completeness(it)
        stats["filled" if val else "null"] += 1
    import re
    jrc = jrc_macro_shares()
    for it in db["items"]:
        crop = JRC_CHECK.get(it["id"])
        if not crop or not it.get("production_italy"):
            continue
        y, js = jrc[crop]
        ist = it["production_italy"]["macro_area_share_pct"]
        diff = max(abs(js[k] - ist[k]) for k in js)
        txt = (f"Quote di produzione {y}: Nord {js['nord']}%, Centro {js['centro']}%, Sud e Isole {js['sud_isole']}%; ISTAT {src['year']}: "
               f"Nord {ist['nord']}%, Centro {ist['centro']}%, Sud e Isole {ist['sud_isole']}% (differenza massima {diff:.1f} punti). ({JRC_URL})")
        dc = it["data_completeness"]
        notes = re.sub(re.escape(JRC_MARK) + r".*?\(https?://[^)\s]+\)", "", dc.get("notes") or "").strip()
        dc["notes"] = re.sub(r"\s{2,}", " ", (notes + " " + JRC_MARK + " " + txt).strip())
    save_json(DATA / "database.json", db)
    print("production_italy:", stats, "| JRC check:", jrc)


if __name__ == "__main__":
    main()
