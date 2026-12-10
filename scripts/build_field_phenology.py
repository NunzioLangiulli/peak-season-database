"""Growth stages observed in the field (EFSA/WUR curated phenology data, Zenodo 17658924) for Italy and the EUFIC zones.

Reads data/raw/efsa_bbch_zenodo/EFSA_CURATED_DATA_v20250616-without-PEP725.db (SQLite, downloaded by the user).
For each product in config/field_phenology_curated.json and each stage (BBCH codes), the observation dates are grouped
by Italian macro-area (GISCO NUTS 2021 regions, data/raw/gisco_nuts) and by EUFIC climate zone (EEA biogeographical
regions, data/raw/eea_biogeo, mapped with metadata.eufic_climatic_zones_legend.<zone>.eea_regions).
Rule (from the config): at least min_obs observations in the area; a month counts when it holds at least min_share_pct.
Writes item.field_phenology only for the products it covers (the key is absent elsewhere). Idempotent.
Usage:  python scripts/build_field_phenology.py   (after build_app_support_metadata.py has set the zone legend once;
        before build_source_registry.py)
"""
import collections
import json
import math
import sqlite3

from common import CONFIG, DATA, load_json, save_json

EFSA_DB = DATA / "raw" / "efsa_bbch_zenodo" / "EFSA_CURATED_DATA_v20250616-without-PEP725.db"
NUTS = DATA / "raw" / "gisco_nuts" / "NUTS_RG_10M_2021_4326_LEVL_2.geojson"
EEA = DATA / "raw" / "eea_biogeo" / "biogeo_regions_3035_simplified.geojson"

# ETRS89 / LAEA Europe (EPSG:3035), ellipsoidal forward formulas (Snyder 1987, as in the EPSG guidance note 7-2)
A, F = 6378137.0, 1 / 298.257222101
E2 = 2 * F - F * F
E = math.sqrt(E2)
LAT0, LON0, FE, FN = math.radians(52), math.radians(10), 4321000.0, 3210000.0


def _q(phi):
    s = math.sin(phi)
    return (1 - E2) * (s / (1 - E2 * s * s) - (1 / (2 * E)) * math.log((1 - E * s) / (1 + E * s)))


QP = _q(math.pi / 2)
B0 = math.asin(_q(LAT0) / QP)
RQ = A * math.sqrt(QP / 2)
D = A * (math.cos(LAT0) / math.sqrt(1 - E2 * math.sin(LAT0) ** 2)) / (RQ * math.cos(B0))


def laea(lon, lat):
    phi, lam = math.radians(lat), math.radians(lon)
    beta = math.asin(_q(phi) / QP)
    b = RQ * math.sqrt(2 / (1 + math.sin(B0) * math.sin(beta) + math.cos(B0) * math.cos(beta) * math.cos(lam - LON0)))
    x = FE + b * D * math.cos(beta) * math.sin(lam - LON0)
    y = FN + (b / D) * (math.cos(B0) * math.sin(beta) - math.sin(B0) * math.cos(beta) * math.cos(lam - LON0))
    return x, y


def _in_ring(x, y, ring):
    inside, j = False, len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i][0], ring[i][1]
        xj, yj = ring[j][0], ring[j][1]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


def _polys(features, key):
    out = []
    for f in features:
        g = f["geometry"]
        for p in (g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]):
            xs = [c[0] for c in p[0]]
            ys = [c[1] for c in p[0]]
            out.append((key(f), (min(xs), min(ys), max(xs), max(ys)), p))
    return out


def _locate(polys, x, y):
    for k, (x0, y0, x1, y1), p in polys:
        if x0 <= x <= x1 and y0 <= y <= y1 and _in_ring(x, y, p[0]) and not any(_in_ring(x, y, h) for h in p[1:]):
            return k
    return None


def main():
    cfg = load_json(CONFIG / "field_phenology_curated.json")
    db = load_json(DATA / "database.json")
    legend = db["metadata"]["eufic_climatic_zones_legend"]
    eea_to_zone = {r: z for z, v in legend.items() if isinstance(v, dict) for r in (v.get("eea_regions") or [])}
    nuts = _polys([f for f in load_json(NUTS)["features"] if f["properties"]["CNTR_CODE"] == "IT"], lambda f: f["properties"]["NUTS_ID"])
    eea = _polys(load_json(EEA)["features"], lambda f: f["properties"]["code"])

    def macro(nid):
        return "nord" if nid[:3] in ("ITC", "ITH") else ("centro" if nid[:3] == "ITI" or nid == "ITF1" else "sud_isole")

    codes = sorted({c for vs in cfg["items"].values() for p in vs for c in p["efsa_crops"]})
    con = sqlite3.connect(f"file:{EFSA_DB}?mode=ro", uri=True)
    rows = con.execute("select CropTypeCode, PhenoStageCode, ObservationDate, Longitude, Latitude, DatasetId from OBSERVATIONS "
                       "where CropTypeCode in (%s) and Longitude is not null and Latitude is not null" % ",".join("?" * len(codes)), codes).fetchall()
    cache = {}
    obs = collections.defaultdict(collections.Counter)      # (crop, stage, 'it'|'zone', area) -> months
    for crop, st, d, lon, lat, ds in rows:
        if not d or len(d) < 7:
            continue
        k = (round(lon, 3), round(lat, 3))
        if k not in cache:
            it_reg = _locate(nuts, lon, lat) if 35 < lat < 48 and 6 < lon < 19 else None
            zone = eea_to_zone.get(_locate(eea, *laea(lon, lat)))
            cache[k] = (macro(it_reg) if it_reg else None, zone)
        mi, zo = cache[k]
        mo = int(d[5:7])
        if mi:
            obs[(crop, st, "italy", mi)][mo] += 1
        if zo:
            obs[(crop, st, "zones", zo)][mo] += 1

    rule = cfg["rule"]

    def summary(crops, stages, scope, area):
        cnt = collections.Counter()
        for c in crops:
            for s in stages:
                cnt.update(obs.get((c, s, scope, area), {}))
        n = sum(cnt.values())
        if n < rule["min_obs"]:
            return None
        return {"months": sorted(m for m, k in cnt.items() if 100 * k / n >= rule["min_share_pct"]), "n": n}

    zones = [z for z, v in legend.items() if isinstance(v, dict) and "eea_regions" in v]
    filled = {}
    for it in db["items"]:
        variants = []
        for p in cfg["items"].get(it["id"], []):
            stages = []
            for st in cfg["stages"]:
                if st["key"] not in p["stages"]:
                    continue
                lab = p.get("stage_labels", {}).get(st["key"], st["label"])
                e = {"stage": st["key"], "bbch": st["bbch"], "label": {"it": lab[0], "en": lab[1]},
                     "italy": {a: summary(p["efsa_crops"], st["bbch"], "italy", a) for a in ("nord", "centro", "sud_isole")},
                     "eufic_zones": {z: summary(p["efsa_crops"], st["bbch"], "zones", z) for z in zones}}
                if any(e["italy"].values()) or any(e["eufic_zones"].values()):
                    stages.append(e)
            if stages:
                variants.append({"efsa_crops": p["efsa_crops"], "crop_label": {"it": p["label"][0], "en": p["label"][1]}, "stages": stages})
        val = None
        if variants:
            val = {"source": "efsa_crop_phenology", "rule": {"min_obs": rule["min_obs"], "min_share_pct": rule["min_share_pct"]},
                   "variants": variants, "note": {"it": cfg["note"][0], "en": cfg["note"][1]}}
            filled[it["id"]] = [(v["crop_label"]["en"], [s["stage"] for s in v["stages"]]) for v in variants]
        if val:
            it["field_phenology"] = val
        else:
            it.pop("field_phenology", None)                 # only the products the EFSA data covers have the field
    save_json(DATA / "database.json", db)
    print("field_phenology:", filled, "| observations read:", len(rows))


if __name__ == "__main__":
    main()
