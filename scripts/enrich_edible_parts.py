"""What is eaten and what is usually discarded (nutrition_and_sustainability.edible_parts), plan approved on 2026-12-07.

Sources (exact matches only, no related products):
- "discarded": USDA SR28, FOOD_DES.Ref_desc ("Description of inedible parts of a food item (refuse), such as seeds or
  bone", SR28 documentation p. 5), through the SR Legacy entry already used for the product (enrich_bioactives.FDC,
  fdc_id -> NDB number from sr_legacy_food.csv). Raw file: data/raw/usda_sr28/sr28asc.zip (not published).
- "edible": the "Scientific Name and Introduction" section of the USDA HB66 chapter of the product
  (enrich_postharvest.MAP, exact chapters only), when it has a sentence describing the edible portion.
The readable English text and the Italian translation are curated by hand in config/edible_parts_curated.json, with the
source quote; this script checks every quote against the source and stops if one no longer matches.
The SR28 refuse percentage is not used, and edible_portion_percentage is not touched.
Products without either source: edible_parts = null (listed in missing_fields) with an internal Italian note.
Usage:  python scripts/enrich_edible_parts.py [--dry-run]     (pipeline step 30a, after enrich_footprint.py)
"""
import argparse
import csv
import io
import re
import sys
import zipfile

from common import CONFIG, DATA, RAW, finalize_completeness, load_json, mark_enriched, save_json
import enrich_bioactives as bio
from enrich_postharvest import MAP, load_hb66
from verify_plant_part import intro

SR28 = RAW / "usda_sr28" / "sr28asc.zip"
FIELD = "nutrition_and_sustainability.edible_parts"
NOTE = "Parti edibili: nessuna descrizione in USDA SR28 (Ref_desc) né in USDA HB66 per una voce esatta del prodotto."


def sr28_refuse():
    """NDB number (no leading zeros) -> Ref_desc."""
    out = {}
    for ln in zipfile.ZipFile(SR28).read("FOOD_DES.txt").decode("latin-1").splitlines():
        f = [x.strip("~") for x in ln.split("^")]
        out[f[0].lstrip("0")] = f[7]
    return out


def fdc_to_ndb():
    z = zipfile.ZipFile(bio.ZIP)
    rows = csv.DictReader(io.StringIO(z.read(bio.PRE + "sr_legacy_food.csv").decode("utf-8")))
    return {r["fdc_id"]: r["NDB_number"].lstrip("0") for r in rows}


def flat(s):
    return re.sub(r"\s+", " ", s or "").strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    cur = load_json(CONFIG / "edible_parts_curated.json")["items"]
    refuse, f2n = sr28_refuse(), fdc_to_ndb()
    chap, _ = load_hb66()
    db = load_json(DATA / "database.json")
    ids = {it["id"] for it in db["items"]}
    errors = [f"curated entry for a product not in the database: {k}" for k in cur if k not in ids]
    stats = {"both": 0, "discarded_only": 0, "edible_only": 0, "null": 0}
    uncurated = []
    for it in db["items"]:
        iid, c = it["id"], cur.get(it["id"], {})
        ep = {"edible": None, "discarded": None, "sources": [], "match": "exact"}
        # --- SR28 (exact SR Legacy entry only)
        v = bio.FDC.get(iid)                     # fdc_id, or (fdc_id, "exact" | "approx")
        fid = v if isinstance(v, int) else (v[0] if v and v[1] == "exact" else None)
        if fid is not None:
            ndb = f2n.get(str(fid))
            src = refuse.get(ndb or "", "")
            d = c.get("discarded")
            if d:
                if d["ndb"] != ndb or d["quote"] != src:
                    errors.append(f"{iid}: SR28 quote/NDB changed (curated {d['ndb']} '{d['quote']}', source {ndb} '{src}')")
                ep["discarded"] = {"it": d["it"], "en": d["en"]}
                ep["sources"].append("usda_sr28")
            elif src:
                uncurated.append(f"{iid}: SR28 {ndb} Ref_desc '{src}' has no curated translation")
        elif c.get("discarded"):
            errors.append(f"{iid}: curated 'discarded' but no exact SR Legacy entry")
        # --- HB66 (exact chapter only)
        e = c.get("edible")
        if e:
            m = MAP.get(iid)
            if not m or m[2] != "exact" or m[0] not in chap:
                errors.append(f"{iid}: curated 'edible' but no exact HB66 chapter")
            elif chap[m[0]]["page"] != e["page"] or flat(e["quote"]) not in flat(intro(chap[m[0]]["text"])):
                errors.append(f"{iid}: HB66 quote not found on page {e['page']} (chapter '{m[0]}')")
            else:
                ep["edible"] = {"it": e["it"], "en": e["en"]}
                ep["sources"].append("usda_hb66")
        ns = it["nutrition_and_sustainability"]
        dc = it["data_completeness"]
        if ep["sources"]:
            ep["sources"] = sorted(ep["sources"], key=["usda_sr28", "usda_hb66"].index)
            ns["edible_parts"] = ep
            stats["both" if len(ep["sources"]) == 2 else "discarded_only" if ep["discarded"] else "edible_only"] += 1
            mark_enriched(it, [FIELD])
            dc["notes"] = (dc.get("notes") or "").replace(NOTE, "").strip()
        else:
            ns["edible_parts"] = None
            stats["null"] += 1
            if NOTE not in (dc.get("notes") or ""):
                dc["notes"] = ((dc.get("notes") or "") + " " + NOTE).strip()
            dc["fields_enriched_via_scraping"] = [f for f in dc["fields_enriched_via_scraping"] if f != FIELD]
        # keep the key next to culinary_waste_reduction
        order = list(ns)
        if order.index("edible_parts") != order.index("culinary_waste_reduction") + 1:
            vals = dict(ns)
            ns.clear()
            for k in order:
                if k == "edible_parts":
                    continue
                ns[k] = vals[k]
                if k == "culinary_waste_reduction":
                    ns["edible_parts"] = vals["edible_parts"]
        finalize_completeness(it)
    print("edible_parts:", stats, "| products with the field:", len(db["items"]) - stats["null"], "of", len(db["items"]))
    for u in uncurated:
        print("  note:", u)
    if errors:
        print("ERRORS (nothing written):")
        for e in errors:
            print("  E", e)
        sys.exit(1)
    if a.dry_run:
        print("dry run: nothing written")
        print("null:", sorted(it["id"] for it in db["items"] if it["nutrition_and_sustainability"]["edible_parts"] is None))
        return
    save_json(DATA / "database.json", db)


if __name__ == "__main__":
    main()
