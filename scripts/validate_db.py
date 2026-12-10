"""Validates data/database.json: formal schema (data/schema.json) + logical checks.

Usage:  python scripts/validate_db.py [--strict] [--report data/validation_report.json]
  --strict  also treats warnings as errors (for the final release)

Checks:
  E = error (exit code 1)   W = warning
  E  compliance with JSON Schema 2020-12 (enums, 12 months, non-empty IT/EN translations, unexpected fields, ...)
  E  unique IDs; image file name = <id>_NN.jpg; gallery files exist; main photo in the gallery;
     image_details aligned with the gallery
  E  keep_away_from pointing to existing IDs other than itself
  E  missing_fields consistent with the actually null fields
  E  min <= max ranges (temperature, humidity, storage days)
  E  is_complete = true only with no missing or to-verify fields
  W  water+macro sum > 105 g/100 g (carbohydrates as starch + sugars, real weight); kcal inconsistent with the macronutrients (> 25% difference)
  W  photos on disk but not in the gallery (run sync_images.py)
  W  ID not starting like the IT name or an IT synonym (mushrooms: after "fungo_")
"""
import json
import re
import sys
import unicodedata

from jsonschema import Draft202012Validator, FormatChecker

from common import DATA, IMAGES, load_json, null_paths


def slug(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "_", s).strip("_")


def main():
    strict = "--strict" in sys.argv
    raw = load_json(DATA / "database.json", raw=True)          # the file as stored, with the corpus references
    schema = load_json(DATA / "schema.json")
    errors, warnings = [], []

    v = Draft202012Validator(schema, format_checker=FormatChecker())
    for e in sorted(v.iter_errors(raw), key=lambda e: list(e.absolute_path)):
        path = "/".join(str(p) for p in e.absolute_path)
        if path.startswith("items/"):
            idx = int(path.split("/")[1])
            path = raw["items"][idx].get("id", idx).__str__() + ":" + "/".join(path.split("/")[2:])
        errors.append(f"[schema] {path}: {e.message[:200]}")

    # shared corpus: every reference must exist, every entry must be used
    corpus = raw.get("shared_descriptions_corpus") or {}
    used = set()

    def refs(o, where):
        if isinstance(o, dict):
            if "corpus_ref" in o:
                used.add(o["corpus_ref"])
                if o["corpus_ref"] not in corpus:
                    errors.append(f"[corpus] {where}: corpus_ref '{o['corpus_ref']}' does not exist in shared_descriptions_corpus")
                return
            for x in o.values():
                refs(x, where)
        elif isinstance(o, list):
            for x in o:
                refs(x, where)
    for it in raw.get("items", []):
        refs(it, it.get("id"))
    for k in sorted(set(corpus) - used):
        warnings.append(f"[corpus] entry '{k}' not used by any product")
    if errors:
        print(f"ERRORS: {len(errors)}")
        for e in errors[:40]:
            print("  E", e)
        sys.exit(1)
    db = load_json(DATA / "database.json")                     # full texts for the logical checks

    # glossary ("?" help): term/short/text in IT and EN, optional footnote (short line on the product page)
    gloss = db["metadata"].get("glossary") or {}

    def bil_ok(v):
        return isinstance(v, dict) and all(isinstance(v.get(l), str) and v[l].strip() for l in ("it", "en"))
    for gid, e in gloss.items():
        for f in ("term", "short", "text"):
            if not bil_ok(e.get(f)):
                errors.append(f"[glossary] {gid}: {f} needs Italian and English text")
        if "footnote" in e and not bil_ok(e["footnote"]):
            errors.append(f"[glossary] {gid}: footnote needs Italian and English text")
        for sl in e.get("section_links") or []:
            if not bil_ok(sl.get("text")) or not all(sl["text"][l] in e["text"][l] for l in ("it", "en")):
                errors.append(f"[glossary] {gid}: section_links text must appear in the IT and EN text")
            if not isinstance(sl.get("field"), str) or not sl["field"].count("."):
                errors.append(f"[glossary] {gid}: section_links field must be a record path")
        for s in e.get("see_also") or []:
            if s not in gloss:
                errors.append(f"[glossary] {gid}: see_also points to a missing entry '{s}'")
    for it in db.get("items", []):
        note = ((it.get("nutrition_and_sustainability") or {}).get("macros_per_100g") or {}).get("carbs_note")
        if note and note not in gloss:
            errors.append(f"{it.get('id')}: macros_per_100g.carbs_note '{note}' is not a glossary entry")

    # user rule (2026-11-20): every text shown by the app starts with a capital letter (display_case.py; fix with
    # capitalize_display_texts.py)
    import display_case
    for path, text in display_case.scan(db):
        errors.append(f"[case] {path}: starts with a lower-case letter: '{text[:60]}'")
    for path, word in display_case.lowercase_proper_nouns(db):
        warnings.append(f"[case] {path}: proper noun in lower case: '{word}'")

    items = db.get("items", [])
    ids = [it.get("id") for it in items]
    # id_redirects: old ids must not be live products, targets must exist
    for old, new in (db["metadata"].get("id_redirects") or {}).items():
        if old in ids:
            errors.append(f"[id_redirects] '{old}' is still a product")
        if new not in ids:
            errors.append(f"[id_redirects] '{old}' -> '{new}': target is not a product")
    dup = {i for i in ids if ids.count(i) > 1}
    if dup:
        errors.append(f"duplicate IDs: {sorted(dup)}")
    idset = set(ids)
    disk = {f.name for f in IMAGES.glob("*.jpg")} if IMAGES.exists() else set()
    referenced = set()

    for it in items:
        iid = it.get("id")
        try:
            # --- immagini
            im = it["images"]
            gal = im["gallery"]
            referenced |= set(gal)
            for f in gal:
                if not re.match(rf"^{re.escape(iid)}_\d{{2}}\.jpg$", f):
                    errors.append(f"{iid}: non-compliant image name '{f}'")
                if f not in disk:
                    errors.append(f"{iid}: image '{f}' missing from assets/images/")
            if im["primary"] and im["primary"] not in gal:
                errors.append(f"{iid}: primary '{im['primary']}' is not in the gallery")
            if gal and not im["primary"]:
                errors.append(f"{iid}: gallery not empty but primary is null")
            if [d["filename"] for d in im["image_details"]] != gal:
                errors.append(f"{iid}: image_details not aligned with the gallery")
            # --- etilene
            kaf = it["ripening_and_storage"]["ethylene_compatibility"]["keep_away_from"]
            for k in kaf:
                if k not in idset or k == iid:
                    errors.append(f"{iid}: keep_away_from -> '{k}' invalid")
            # --- intervalli
            ph = it["ripening_and_storage"]["postharvest_physiology"]
            for key in ("optimal_temperature_c", "optimal_humidity_percent"):
                r = ph[key]
                if r and r["min"] > r["max"]:
                    errors.append(f"{iid}: {key} min > max")
            for key in ("room_temp_days", "refrigerated_days"):
                r = ph["estimated_shelf_life_days"][key]
                if r and r[0] > r[1]:
                    errors.append(f"{iid}: {key} [min,max] inverted")
            # --- completezza
            dc = it["data_completeness"]
            real = set(null_paths(it))
            listed = set(dc["missing_fields"])
            if real - listed:
                errors.append(f"{iid}: null fields not listed in missing_fields: {sorted(real - listed)[:6]}")
            if listed - real:
                errors.append(f"{iid}: missing_fields lists non-null fields: {sorted(listed - real)[:6]}")
            if dc["is_complete"] and (real or dc.get("fields_pending_verification")):
                errors.append(f"{iid}: is_complete=true but there are missing or to-verify fields")
            # --- nutritional plausibility
            n = it["nutrition_and_sustainability"]
            m = n["macros_per_100g"]
            # carbs_g follows CREA/BDA-IEO: available carbohydrates expressed as monosaccharide equivalents (starch x 1.1),
            # so for starchy foods it exceeds the real weight; starch_g + sugars_g are real weights and are used instead
            carb_mass = m["starch_g"] + m["sugars_g"] if m.get("starch_g") is not None and m.get("sugars_g") is not None else m["carbs_g"]
            parts = [n["water_percentage"], carb_mass, m["proteins_g"], m["fats_g"], m["fiber_g"]]
            if all(p is not None for p in parts) and sum(parts) > 105:
                warnings.append(f"{iid}: water+macros = {sum(parts):.1f} g/100 g (> 105)")
            if n["kcal_per_100g"] is not None and all(m[k] is not None for k in ("carbs_g", "proteins_g", "fats_g", "fiber_g")):
                calc = 3.75 * m["carbs_g"] + 4 * m["proteins_g"] + 9 * m["fats_g"] + 2 * m["fiber_g"]
                if calc > 5 and abs(calc - n["kcal_per_100g"]) / max(calc, n["kcal_per_100g"]) > 0.25:
                    warnings.append(f"{iid}: declared kcal {n['kcal_per_100g']} vs computed from macros ~{calc:.0f}")
            # --- ID
            # the ID is stable (used in file names and saved favourites): it only needs to start like the IT name or one of
            # its IT synonyms (first word, first 3 letters, so "cima" matches "Cime"); "fungo_" / "Fungo" are skipped for mushrooms
            # (e.g. fungo_ovolo for "Ovolo Buono") (2026-12-08)
            names_it = [it["names"]["it"]] + list(((it["names"].get("synonyms") or {}).get("it")) or [])
            words = [w for w in (slug(re.split(r"[\s(/,]", n.removeprefix("Fungo ").removeprefix("fungo "))[0]) for n in names_it if n) if w]
            core = iid.removeprefix("fungo_")
            if not any(core[:3] == w[:3] for w in words):
                warnings.append(f"{iid}: ID not very consistent with the IT name '{it['names']['it']}'")
        except (KeyError, TypeError) as e:  # broken structure: already reported by the schema
            errors.append(f"{iid}: structure cannot be evaluated ({type(e).__name__}: {e})")

    orphan = sorted(f for f in disk - referenced if re.match(r"^[a-z0-9_]+_\d{2}\.jpg$", f))
    if orphan:
        warnings.append(f"{len(orphan)} photos on disk not in the gallery (run sync_images.py): {orphan[:8]}")

    pend = sum(len(it["data_completeness"].get("fields_pending_verification", [])) for it in items)
    miss = sum(len(it["data_completeness"]["missing_fields"]) for it in items)
    complete = sum(it["data_completeness"]["is_complete"] for it in items)
    print(f"Products: {len(items)} | complete: {complete} | missing fields: {miss} | fields to verify: {pend} | "
          f"referenced images: {len(referenced)}")
    print(f"ERRORS: {len(errors)}   WARNINGS: {len(warnings)}")
    for e in errors[:60]:
        print("  E", e)
    if len(errors) > 60:
        print(f"  ... {len(errors) - 60} more errors")
    for w in warnings[:40]:
        print("  W", w)
    if len(warnings) > 40:
        print(f"  ... {len(warnings) - 40} more warnings")
    if "--report" in sys.argv:
        p = sys.argv[sys.argv.index("--report") + 1]
        with open(p, "w", encoding="utf-8") as f:
            json.dump({"errors": errors, "warnings": warnings, "items": len(items), "missing_fields": miss,
                       "pending_verification": pend}, f, ensure_ascii=False, indent=2)
    sys.exit(1 if errors or (strict and warnings) else 0)


if __name__ == "__main__":
    main()
