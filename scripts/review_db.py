"""Independent review of the whole database against the raw sources (read-only: it never writes database.json).

Every block is recomputed here from the files in data/raw/ and scripts/config/ without calling the enrichment scripts, so a bug
in one of them shows up as a difference. Results go to data/raw/review_findings.json (local) and are printed by block.

Usage:  python scripts/review_db.py [block ...]        blocks: see BLOCKS at the end; default = all
"""
import json
import re
import sys
from collections import Counter, defaultdict

from common import DATA, RAW, load_json

MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
F = defaultdict(list)          # block -> [(product, check, detail)]
N = Counter()                  # block -> values compared


def add(block, pid, check, detail=""):
    F[block].append({"product": pid, "check": check, "detail": str(detail)})


def number(s):
    s = str(s).strip().replace(",", ".").lower()
    if s in ("tr", "traccia", "tracce"):
        return 0.0
    try:
        return float(s)
    except ValueError:
        return None


# ------------------------------------------------------------------ nutrition
# Reg. (EU) 1169/2011, Annex XIII, part A
NRV = {"vitamin_a": 800, "vitamin_d": 5, "vitamin_e": 12, "vitamin_k": 75, "vitamin_c": 80, "thiamin": 1.1, "riboflavin": 1.4,
       "niacin": 16, "vitamin_b6": 1.4, "folate": 200, "vitamin_b12": 2.5, "biotin": 50, "pantothenic_acid": 6,
       "potassium": 2000, "chloride": 800, "calcium": 800, "phosphorus": 700, "magnesium": 375, "iron": 14, "zinc": 10,
       "copper": 1, "manganese": 2, "fluoride": 3.5, "selenium": 55, "iodine": 150}
CREA_ROWS = {"kcal": r"^energia \(kcal", "kj": r"^energia \(kj", "water": r"^acqua", "protein": r"^proteine \(", "fat": r"^lipidi \(",
             "carbs": r"^carboidrati disponibili", "starch": r"^amido", "sugars": r"^zuccheri solubili", "fiber": r"^fibra (totale|alimentare)",
             "edible": r"^parte edibile", "sodium": r"^sodio", "potassium": r"^potassio", "calcium": r"^calcio", "phosphorus": r"^fosforo",
             "magnesium": r"^magnesio", "iron": r"^ferro", "zinc": r"^zinco", "copper": r"^rame", "selenium": r"^selenio",
             "manganese": r"^manganese", "iodine": r"^iodio", "thiamin": r"^tiamina", "riboflavin": r"^riboflavina", "niacin": r"^niacina",
             "folate": r"^folati", "vitamin_c": r"^vitamina c", "vitamin_e": r"^vitamina e", "vitamin_b6": r"^vitamina b6",
             "vitamin_a": r"retinolo eq", "vitamin_d": r"^vitamina d", "vitamin_k": r"^vitamina k", "vitamin_b12": r"^vitamina b12",
             "beta_carotene": r"carotene"}
BDA_ROWS = {**CREA_ROWS, "protein": r"^proteine totali", "fat": r"^lipidi totali", "sugars": r"^(carboidrati|zuccheri) solubili",
            "kcal": None, "kj": None, "thiamin": r"^(tiamina|vitamina b1)", "riboflavin": r"^(riboflavina|vitamina b2)",
            "folate": r"^folat|^acido folico", "vitamin_e": r"^vitamina e", "sodium": r"^sodio"}
FDC_NBR = {"water": "255", "kcal": "208", "kj": "268", "protein": "203", "fat": "204", "fiber": "291", "sugars": "269", "starch": "209",
           "sodium": "307", "potassium": "306", "calcium": "301", "magnesium": "304", "phosphorus": "305", "iron": "303", "zinc": "309",
           "copper": "312", "manganese": "315", "selenium": "317", "vitamin_c": "401", "thiamin": "404", "riboflavin": "405",
           "niacin": "406", "vitamin_b6": "415", "folate": "417", "vitamin_b12": "418", "vitamin_a": "320", "vitamin_e": "323",
           "vitamin_k": "430", "vitamin_d": "328", "beta_carotene": "321", "carbs_diff": "205"}


def crea_values(code):
    p = RAW / "crea" / f"{code}.json"
    if not p.exists():
        return None
    out = {}
    for x in load_json(p)["values"].values():
        for k, pat in CREA_ROWS.items():
            if re.search(pat, x["raw"].lower()):
                out.setdefault(k, x["v"])
    return out


def bda_values(code):
    p = RAW / "bda" / f"{code}.json"
    if not p.exists():
        return None
    out = {}
    for fam in load_json(p)["raw_components"]:
        for c in fam["components"]:
            n, v = c["dscomp"].lower().strip(), number(c["valore"])
            if v is None:
                continue
            if n == "energia, ric con fibra":
                out["kcal" if c["cnum"].strip() == "kcal" else "kj"] = v
            for k, pat in BDA_ROWS.items():
                if pat and re.search(pat, n):
                    out.setdefault(k, v)
    return out


_FDC = {}


def fdc_all():
    """Whole SR Legacy release: fdc_id -> {"_d": description, nutrient number: amount}."""
    if not _FDC:
        import csv
        import io
        import zipfile
        z = zipfile.ZipFile(next((RAW / "fdc_sr_legacy").glob("*.zip")))
        name = {n.rsplit("/", 1)[-1]: n for n in z.namelist()}

        def rows(n):
            return csv.DictReader(io.TextIOWrapper(z.open(name[n]), encoding="utf-8"))
        nbr = {r["id"]: r["nutrient_nbr"].split(".")[0] for r in rows("nutrient.csv")}
        for r in rows("food.csv"):
            _FDC[r["fdc_id"]] = {"_d": r["description"]}
        for r in rows("food_nutrient.csv"):
            if r["amount"]:
                _FDC[r["fdc_id"]][nbr.get(r["nutrient_id"])] = float(r["amount"])
    return _FDC


def fdc_values(fid):
    f = fdc_all().get(str(fid))
    if not f:
        return None
    out = {k: f[n] for k, n in FDC_NBR.items() if n in f}
    if "carbs_diff" in out:
        out["carbs"] = round(out["carbs_diff"] - out.get("fiber", 0), 2)
    return out


def close(a, b, tol=0.011):
    return a is not None and b is not None and abs(a - b) <= max(tol, abs(b) * 0.006)


def expected_claims(v):
    """Conditions of the annex to Reg. (EC) 1924/2006 for solids, per 100 g."""
    c = set()
    k = v.get("kcal")
    if k is not None and k <= 40:
        c.add("low energy")
    if v.get("fat") is not None:
        c |= {"fat-free"} if v["fat"] <= 0.5 else {"low fat"} if v["fat"] <= 3 else set()
    if v.get("sugars") is not None:
        c |= {"sugars-free"} if v["sugars"] <= 0.5 else {"low sugars"} if v["sugars"] <= 5 else set()
    if v.get("sodium") is not None:
        s = v["sodium"]
        c |= {"sodium-free or salt-free"} if s <= 5 else {"very low sodium/salt"} if s <= 40 else {"low sodium/salt"} if s <= 120 else set()
    if v.get("fiber") is not None:
        per = v["fiber"] / k * 100 if k else 0
        c |= {"high fibre"} if v["fiber"] >= 6 or per >= 3 else {"source of fibre"} if v["fiber"] >= 3 or per >= 1.5 else set()
    if v.get("protein") is not None and k:
        q = v["protein"] * 4 / k
        c |= {"high protein"} if q >= 0.2 else {"source of protein"} if q >= 0.12 else set()
    for key, ref in NRV.items():
        if v.get(key) is not None:
            q = v[key] / ref
            nm = key.replace("_", " ")
            c |= {f"high {nm}"} if q >= 0.3 else {f"source of {nm}"} if q >= 0.15 else set()
    return c


def review_nutrition(db):
    B = "nutrition"
    path = {"kcal": "kcal_per_100g", "kj": "kj_per_100g", "water": "water_percentage", "edible": "edible_portion_percentage"}
    mac = {"carbs": "carbs_g", "sugars": "sugars_g", "starch": "starch_g", "protein": "proteins_g", "fat": "fats_g", "fiber": "fiber_g"}
    for it in db["items"]:
        pid, n, sc = it["id"], it["nutrition_and_sustainability"], it["sources_by_topic"]["source_codes"]
        basis = (n["data_basis"] or {}).get("en", "")
        src = {}
        for key, rx, fn in (("crea", r"CREA (\d{6})", crea_values), ("bda_ieo", r"BDA-IEO (\d+)", bda_values), ("usda_fdc", r"fdcId (\d+)", fdc_values)):
            m = re.search(rx, basis)
            if m:
                src[key] = fn(m.group(1))
                if not src[key]:
                    add(B, pid, "raw file missing", f"{key} {m.group(1)}")
        if sc.get("usda_fdc") and "usda_fdc" not in src:
            src["usda_fdc_extra"] = fdc_values(sc["usda_fdc"]["fdc_id"])
        order = [k for k, _ in sorted(((k, basis.find({"crea": "CREA", "bda_ieo": "BDA-IEO", "usda_fdc": "fdcId"}[k])) for k in src if k != "usda_fdc_extra"),
                                      key=lambda t: t[1])]
        got = {k: n[p] for k, p in path.items()} | {k: n["macros_per_100g"][p] for k, p in mac.items()}
        for k, v in got.items():
            exp = next(((s, src[s][k]) for s in order if src[s] and src[s].get(k) is not None), None)
            N[B] += 1
            if v is None and exp:
                add(B, pid, f"{k}: null but the source has it", exp)
            elif v is not None and not exp:
                add(B, pid, f"{k}: value without a source value", v)
            elif v is not None and not close(v, exp[1]):
                add(B, pid, f"{k}: differs", f"db {v} / {exp[0]} {exp[1]}")
        listed = {x["key"]: x for x in n["vitamins"] + n["minerals"]}
        for k, x in listed.items():
            s = src.get(x["source"]) or (src.get("usda_fdc_extra") if x["source"] == "usda_fdc" else None)
            N[B] += 1
            if not s:
                add(B, pid, f"{k}: source {x['source']} not in data_basis", x["amount"])
            elif k == "vitamin_a" and x["source"] == "usda_fdc":      # USDA gives RAE, the database RE (about twice for plants)
                if not 1.7 <= x["amount"] / s[k] <= 2.6:
                    add(B, pid, "vitamin_a: RE not consistent with the RAE of USDA", f"db {x['amount']} RE / {s[k]} RAE")
            elif not close(x["amount"], s.get(k)):
                add(B, pid, f"{k}: differs", f"db {x['amount']} / {x['source']} {s.get(k)}")
            if k in NRV:
                p = round(x["amount"] / NRV[k] * 100, 1)
                if x["percent_nrv"] is None or abs(p - x["percent_nrv"]) > 0.11:
                    add(B, pid, f"{k}: %NRV", f"db {x['percent_nrv']} / {p}")
        for k in list(NRV) + ["sodium"]:
            exp = next((src[s][k] for s in order if src[s] and src[s].get(k)), None)
            if exp and k not in listed:
                add(B, pid, f"{k}: in the source but not listed", exp)
        if n["macros_per_100g"].get("salt_g") is not None and "sodium" in listed and \
                abs(n["macros_per_100g"]["salt_g"] - listed["sodium"]["amount"] * 0.0025) > 0.002:
            add(B, pid, "salt != sodium x 2.5", n["macros_per_100g"]["salt_g"])
        # plausibility: Atwater energy (4/4/9/2) and mass balance
        if all(got[k] is not None for k in ("kcal", "protein", "carbs", "fat")):
            e = 4 * got["protein"] + 3.75 * got["carbs"] + 9 * got["fat"] + 2 * (got["fiber"] or 0)
            if abs(e - got["kcal"]) > max(8, 0.15 * e):
                add(B, pid, "energy vs macronutrients", f"db {got['kcal']} / computed {e:.0f}")
        if got["kcal"] and got["kj"] and abs(got["kj"] / got["kcal"] - 4.184) > 0.15 and got["kcal"] > 15:
            add(B, pid, "kJ/kcal ratio", f"{got['kj']}/{got['kcal']}")
        if all(got[k] is not None for k in ("water", "protein", "carbs", "fat")):
            t = got["water"] + got["protein"] + got["carbs"] + got["fat"] + (got["fiber"] or 0)
            if t > 103 or t < 85:
                add(B, pid, "mass balance", f"{t:.1f} g per 100 g")
        if got["carbs"] is not None and (got["sugars"] or 0) + (got["starch"] or 0) > got["carbs"] * 1.12 + 0.5:
            add(B, pid, "sugars + starch > carbohydrates", f"{got['sugars']}+{got['starch']} > {got['carbs']}")
        v = {k: x for k, x in got.items() if x is not None} | {k: x["amount"] for k, x in listed.items()}
        exp, db_c = expected_claims(v), {c.lower() for c in (n["nutrition_claims_eu"] or {}).get("en", [])}
        if exp - db_c:
            add(B, pid, "claims missing", sorted(exp - db_c))
        if db_c - exp:
            add(B, pid, "claims not supported", sorted(db_c - exp))
        pr = n.get("protein_reference")
        if pr and got["protein"] is not None:
            if pr["protein_g_per_100g"] != got["protein"]:
                add(B, pid, "protein_reference value", f"{pr['protein_g_per_100g']} / {got['protein']}")
            if got["kcal"] and abs(pr["energy_from_protein_percent"] - got["protein"] * 400 / got["kcal"]) > 0.15:
                add(B, pid, "energy from protein", pr["energy_from_protein_percent"])
        po = n.get("reference_portion")
        if po and po.get("grams"):
            for a, b in (("kcal", got["kcal"]), ("proteins_g", got["protein"]), ("fiber_g", got["fiber"])):
                if po.get(a) is not None and b is not None and abs(po[a] - b * po["grams"] / 100) > (0.6 if a == "kcal" else 0.06):
                    add(B, pid, f"portion {a}", f"db {po[a]} / {b * po['grams'] / 100:.2f}")


# ------------------------------------------------------------------ seasonality
IT_MONTHS = ["GENNAIO", "FEBBRAIO", "MARZO", "APRILE", "MAGGIO", "GIUGNO", "LUGLIO", "AGOSTO", "SETTEMBRE", "OTTOBRE", "NOVEMBRE", "DICEMBRE"]
AREAS = ("nord", "centro", "sud_isole")
ON = {"primizie", "in_season", "peak_season", "end_of_season", "from_storage"}
LET = {"in_season": "S", "peak_season": "P", "primizie": "p", "end_of_season": "f", "from_storage": "C", "out_of_season": ".",
       "not_applicable": "-", "unknown": "?"}


def sh(v):
    return "".join(LET.get(x, "?") for x in v) if v else "null"


def index():
    return {i["id"]: i for i in load_json(DATA / "items_index.json")["items"]}


def eufic_tables(keys, raw):
    fresh, stored = {}, {}
    for k in keys:
        t = stored if "(stored)" in k else fresh
        for g in ("Fruit", "Vegetable"):
            for month, country in raw[g].get(k, []):
                if month.strip().capitalize() in MONTHS:
                    t.setdefault(country.strip(), [False] * 12)[MONTHS.index(month.strip().capitalize())] = True
    return fresh, stored


def review_seasonality(db):
    B = "seasonality"
    idx, raw = index(), load_json(RAW / "eufic_fvlist.json")
    zmap = load_json(DATA.parent / "scripts" / "config" / "eufic_zone_map.json")["countries"]
    wwf, gp = load_json(RAW / "wwf_calendar.json")["rows"], load_json(RAW / "greenpeace_months.json")
    odc = load_json(RAW / "odc_tables.json")["areas"]
    used_keys = set()
    for it in db["items"]:
        pid, s, src = it["id"], it["seasonality"], idx[it["id"]]["sources"]
        fresh, stored = eufic_tables(src.get("eufic_keys") or [], raw)
        used_keys |= set(src.get("eufic_keys") or [])
        countries = set(fresh) | set(stored)
        byc = s.get("eufic_by_country") or {}
        N[B] += 12 * len(countries)
        if set(byc) != countries:
            add(B, pid, "EUFIC countries differ", sorted(set(byc) ^ countries))
        for c in countries & set(byc):
            if byc[c] != fresh.get(c, [False] * 12):
                add(B, pid, "EUFIC months differ", c)
        zsrc = s.get("eufic_zone_sources") or {}
        for z, v in s["eufic_climatic_zones"].items():
            cs = [c for c in countries if zmap.get(c, {}).get("zone") == z]
            declared = (zsrc.get(z) or {}).get("source")
            if cs and declared != "eufic_map":
                add(B, pid, "EUFIC data exist but the zone cites another source", f"{z}: {declared}")
            if not cs or declared != "eufic_map" or not v:
                continue
            N[B] += 12
            f = [sum(fresh.get(c, [False] * 12)[m] for c in cs) / len(cs) for m in range(12)]
            st = [sum(stored.get(c, [False] * 12)[m] for c in cs) / len(cs) for m in range(12)]
            for m in range(12):
                x = v[m]
                if f[m] >= 0.5 and x not in ("in_season", "peak_season"):
                    add(B, pid, "EUFIC zone: >= half of the countries in season, state not in season", f"{z} {MONTHS[m][:3]} {x} fresh {f[m]:.2f}")
                if f[m] < 0.5 and x in ("in_season", "peak_season"):
                    add(B, pid, "EUFIC zone: in season below half of the countries", f"{z} {MONTHS[m][:3]} {x} fresh {f[m]:.2f} stored {st[m]:.2f}")
                if f[m] == 0 and st[m] == 0 and x in ON:
                    add(B, pid, "EUFIC zone: positive state with no country", f"{z} {MONTHS[m][:3]} {x}")
                if x == "peak_season" and not (len(cs) >= 2 and f[m] == f[m - 1] == f[(m + 1) % 12] == 1):
                    add(B, pid, "EUFIC zone: peak not supported", f"{z} {MONTHS[m][:3]}")
        # ---- Italian votes
        votes, n, names = [0.0] * 12, 0, []
        if src.get("wwf_row"):
            n += 1
            names.append("WWF")
            for m, x in wwf[src["wwf_row"]]["months"].items():
                votes[int(m) - 1] += 1 if x == "in_season" else 0.5
        if src.get("greenpeace_name"):
            key = [k for k in gp if k.split(":", 1)[1] == src["greenpeace_name"]]
            if key:
                n += 1
                names.append("Greenpeace")
                for mm in gp[key[0]]:
                    votes[IT_MONTHS.index(mm)] += 1
        if src.get("altroconsumo_url"):
            p = RAW / "altroconsumo" / (src["altroconsumo_url"].rstrip("/").rsplit("/", 1)[-1] + ".json")
            a = load_json(p)["months"] if p.exists() else {}
            if a:
                n += 1
                names.append("Altroconsumo")
                for m, x in a.items():
                    votes[int(m) - 1] += 1 if x == "in_season" else 0.5
        if fresh.get("Italy"):
            n += 1
            names.append("EUFIC-IT")
            for m in range(12):
                votes[m] += fresh["Italy"][m]
        cb = (s.get("curve_basis") or {}).get("it", "")
        voted = not cb or cb.startswith("Curva dal voto")
        for a in AREAS + ("national",):
            v = s["italy_national"] if a == "national" else s["italy_macro_areas"].get(a)
            vv, nn = list(votes), n
            if a != "national" and src.get("odc_pdf_row"):
                nn += 1
                for m in odc[a][src["odc_pdf_row"]]["harvest"]:
                    vv[m - 1] += 1
            if not nn or not v or v[0] == "not_applicable" or s.get("italy_source"):
                continue
            N[B] += 12
            sc = [x / nn for x in vv]
            for m in range(12):
                if sc[m] >= 0.5 and v[m] == "out_of_season":
                    add(B, pid, "Italy: majority of the sources in season, database out of season" + ("" if voted else " (computed curve)"), f"{a} {MONTHS[m][:3]} score {sc[m]:.2f}")
                if sc[m] == 0 and v[m] in ON - {"from_storage"}:
                    add(B, pid, "Italy: positive month without any vote" + ("" if voted else " (computed curve)"), f"{a} {MONTHS[m][:3]} {v[m]}")
                if voted and v[m] == "peak_season" and sc[m] < 0.999:
                    add(B, pid, "Italy: voted peak without full agreement", f"{a} {MONTHS[m][:3]} score {sc[m]:.2f}")
        # ---- shape: the national curve against the three areas, runs, harvest
        areas = [s["italy_macro_areas"].get(a) for a in AREAS]
        nat = s["italy_national"]
        cc = s.get("italy_crosscheck")                         # ministerial calendar: months the database does not have
        if cc:
            N[B] += len(cc["months"])
            if cc["months_not_in_database"]:
                add(B, pid, "ministerial calendar: months off season in the database", str(cc["months_not_in_database"]))
        for ev in it["agricultural_calendar_italy"].get("harvest_evidence") or []:
            N[B] += len(ev["months"])
            if ev["months_not_in_database"]:
                add(B, pid, "PDO/PGI or regional harvest months outside the calendar", f"{ev['designation']} {ev['macro_area']} {ev['months_not_in_database']}")
        if nat and all(areas):
            for m in range(12):
                if nat[m] == "peak_season" and all(a[m] == "out_of_season" for a in areas):
                    add(B, pid, "national peak while every area is out of season", MONTHS[m][:3])
                elif nat[m] in ON and all(a[m] == "out_of_season" for a in areas):
                    add(B, pid, "national positive while every area is out of season", MONTHS[m][:3])
        for a in AREAS:
            v = s["italy_macro_areas"].get(a)
            hv = (it["agricultural_calendar_italy"].get(a) or {}).get("harvest_months") or []
            if v and v[0] != "not_applicable":
                off = [m for m in hv if v[m - 1] == "out_of_season"]
                if off:
                    add(B, pid, "harvest month marked out of season", f"{a} {off} {sh(v)}")
                if hv and all(m not in hv for m in range(1, 13) if v[m - 1] in ("in_season", "peak_season")):
                    add(B, pid, "no season/peak month falls in the harvest", f"{a} {hv} {sh(v)}")
                nt = ((s.get("derivation_notes") or {}).get("en") or "").lower()
                if "peak_season" in v and "no peak" in nt:
                    add(B, pid, "source note says no peak but the curve has one", a)
                for m in range(12):
                    if v[m] in ("primizie", "end_of_season") and v[m - 1] == v[(m + 1) % 12] == "peak_season":
                        add(B, pid, "edge state inside a peak", f"{a} {sh(v)}")
                    if v[m] == "out_of_season" and v[m - 1] in ON and v[(m + 1) % 12] in ON:
                        add(B, pid, "single off-season month between two positive ones", f"{a} {sh(v)}")
        if not any(areas) or (n == 1 and names == ["Altroconsumo"] and areas[0][0] != "not_applicable"):
            add(B, pid, "Italian seasonality missing or based on Altroconsumo alone", f"{names} {sh(areas[0])}")
    left = [k for g in ("Fruit", "Vegetable") for k in raw[g] if k not in used_keys]
    add(B, "-", "EUFIC entries not linked to any product", left)


# ------------------------------------------------------------------ storage and ethylene
CFG = DATA.parent / "scripts" / "config"
KADER = ["very_low", "low", "moderate", "high", "very_high", "extremely_high"]
UNIT = {"D": 1, "W": 7, "M": 30, "Y": 365}


def fk_days(v):
    if not v:
        return None
    m = re.match(r"(\d+)-(\d+)([DWMY])", v)
    return [int(m.group(1)) * UNIT[m.group(3)], int(m.group(2)) * UNIT[m.group(3)]]


def celsius(t):
    """First temperature (or range) in a UC Davis text, in °C."""
    t = t.replace("\u2212", "-").replace("\u2013", "-")
    m = re.search(r"(-?\d+(?:\.\d+)?)\s*°?\s*C?\s*(?:±\s*(\d+(?:\.\d+)?)|(?:-|to|a)\s*(-?\d+(?:\.\d+)?))?\s*°\s*C", t)
    if not m:
        return None
    a = float(m.group(1))
    if m.group(2):
        return a - float(m.group(2)), a + float(m.group(2))
    return (a, float(m.group(3))) if m.group(3) else (a, a)


def review_storage(db):
    B = "storage"
    items = {i["id"]: i for i in db["items"]}
    fk = load_json(RAW / "foodkeeper_produce.json")
    uc = load_json(RAW / "ucdavis_extract.json")["sheets"]
    ch = load_json(CFG / "hb66_chilling_freezing.json")
    grp = load_json(CFG / "hb66_compatibility_groups.json")
    kad = load_json(CFG / "kader_respiration_classes.json")["items"]
    cur = load_json(CFG / "hb66_chapter_curated.json")["items"]
    eth = load_json(CFG / "ethylene_curated.json")["items"]
    pages = (RAW / "usda_hb66.txt").read_text(encoding="utf-8", errors="replace")
    flat = re.sub(r"[^a-z0-9]", "", pages.lower())

    def e(i):
        return i["ripening_and_storage"]["ethylene_compatibility"]
    strong = {k for k, i in items.items() if e(i).get("ethylene_production_class") in ("high", "very_high", "extremely_high")}
    for name, table in (("hb66_chapter_curated", cur), ("ethylene_curated", eth)):
        for pid, c in table.items():
            for part in re.split(r"\[?\.\.\.\]?|\u2026|;|\|", c.get("quote", "")):
                q = re.sub(r"[^a-z0-9]", "", part.lower())
                if len(q) > 25:
                    N[B] += 1
                    if q not in flat:
                        add(B, pid, f"quote not found literally in HB66 ({name})", part.strip()[:140])
    for pid, it in items.items():
        r = it["ripening_and_storage"]
        ph, sl, ci, ec = r["postharvest_physiology"], r["postharvest_physiology"]["estimated_shelf_life_days"], r["postharvest_physiology"]["chilling_injury"], e(it)
        sc = it["sources_by_topic"]["source_codes"]
        # FoodKeeper
        k = fk["mapping"].get(pid)
        if k and str(k) not in fk["products"]:
            add(B, pid, "FoodKeeper id mapped but missing from the extract", k)
        elif k:
            name, pantry, fridge, freezer = fk["products"][str(k)]
            for f, src in (("room_temp_days", pantry), ("refrigerated_days", fridge)):
                N[B] += 1
                if fk_days(src) and sl.get(f) != fk_days(src):
                    add(B, pid, f"FoodKeeper {f}", f"db {sl.get(f)} / {name} {src}")
                if not src and sl.get(f):
                    add(B, pid, f"FoodKeeper has no {f} but the database does", f"{sl[f]} ({name})")
            if freezer and sl.get("in_freezer_months") is not None and abs(sl["in_freezer_months"] - fk_days(freezer)[1] / 30) > 0.1:
                add(B, pid, "FoodKeeper freezer months", f"db {sl['in_freezer_months']} / {freezer}")
        elif sl.get("room_temp_days") or sl.get("refrigerated_days"):
            add(B, pid, "home storage days without a FoodKeeper entry", f"{sl.get('room_temp_days')} {sl.get('refrigerated_days')}")
        # UC Davis
        u = uc.get(sc.get("uc_davis") or "")
        ot = ph.get("optimal_temperature_c")
        if u and ot and u.get("T"):
            c = celsius(u["T"])
            N[B] += 1
            if c and (min(c) - 1.5 > ot["max"] or max(c) + 1.5 < ot["min"]):
                add(B, pid, "optimal temperature far from UC Davis", f"db {ot['min']}-{ot['max']} / {u['T'][:60]} ({sc.get('uc_davis_match')})")
        rh = ph.get("optimal_humidity_percent")
        if u and rh and u.get("RH"):
            m = re.search(r"(\d{2,3})\s*(?:-|to|\u2013)\s*(\d{2,3})", u["RH"])
            if m and (int(m.group(1)) > rh["max"] + 2 or int(m.group(2)) < rh["min"] - 2):
                add(B, pid, "humidity far from UC Davis", f"db {rh} / {u['RH'][:40]}")
        # chilling table
        c = ch["chilling"].get(pid)
        if c:
            N[B] += 2
            got = ci.get("lowest_safe_range_c") or {}
            if [got.get("min"), got.get("max")] != c["c"]:
                add(B, pid, "chilling range differs from HB66 Table 1", f"db {got} / {c['c']}")
            if ot and ot["max"] < c["c"][0]:
                add(B, pid, "optimal temperature below the whole safe range", f"{ot} / {c['c']} ({c['row']})")
        # Kader
        if pid in kad:
            N[B] += 1
            if kad[pid][1] == "exact" and ph["respiration_rate_class"] != kad[pid][0]:
                add(B, pid, "Kader class", f"db {ph['respiration_rate_class']} / {kad[pid]}")
        lv = (r.get("perishability") or {}).get("level")
        if lv and ph.get("respiration_rate_class") and lv != KADER.index(ph["respiration_rate_class"]) + 1:
            add(B, pid, "perishability level != respiration class", f"{lv} / {ph['respiration_rate_class']}")
        # ethylene
        N[B] += 1
        want = sorted(strong - {pid}) if ec.get("sensitive_to_ethylene") is True else []
        if sorted(ec.get("keep_away_from") or []) != want:
            add(B, pid, "keep_away_from not consistent with producers", f"{sorted(set(ec.get('keep_away_from') or []) ^ set(want))}")
        cls = ec.get("ethylene_production_class")
        if cls and ec.get("produces_ethylene") is not None and ec["produces_ethylene"] != (KADER.index(cls) >= 2):
            add(B, pid, "produces_ethylene vs class", f"{ec['produces_ethylene']} / {cls}")
        if r.get("ripening_type") == "climaterico" and cls in ("very_low", None):
            add(B, pid, "climacteric with very low or unknown ethylene", cls)
        if r.get("ripening_type") == "non_climaterico" and cls in ("high", "very_high"):
            add(B, pid, "non-climacteric with high ethylene", cls)
        # compatibility groups
        g = r.get("storage_compatibility")
        if g:
            for o in g["compatible_with"]:
                og = items[o]["ripening_and_storage"].get("storage_compatibility") or {} if o in items else None
                N[B] += 1
                if og is None:
                    add(B, pid, "compatible with an unknown product", o)
                elif og.get("group") != g["group"]:
                    add(B, pid, "compatible with another group", o)
                elif pid not in og["compatible_with"]:
                    add(B, pid, "compatibility not symmetric", o)
                if o in (ec.get("keep_away_from") or []) or pid in (e(items[o]).get("keep_away_from") or []):
                    add(B, pid, "compatible and keep away at the same time", o)
            if ot and (ot["min"] > g["temperature_c"]["max"] + 3 or ot["max"] < g["temperature_c"]["min"] - 3):
                add(B, pid, "group temperature far from the optimum", f"{g['group']} {g['temperature_c']} / {ot}")
        # home advice against physiology
        loc = (r.get("home_storage") or {}).get("location")
        ct = ci.get("critical_temperature_c")
        if loc == "fridge" and ci.get("susceptible") and ct and ct >= 7:
            add(B, pid, "fridge advised for a product with an injury threshold >= 7 °C", ct)
        if loc in ("room_temperature", "cool_dry_pantry") and sl.get("room_temp_mode") == "fridge_only":
            add(B, pid, "room temperature advised but FoodKeeper says fridge only", loc)
        a, b = sl.get("refrigerated_days"), sl.get("commercial_optimal_days")
        if a and b and a[1] > b[1] * 2:
            add(B, pid, "home fridge days more than twice the professional ones", f"{a} / {b}")
        fz = ph.get("freezing_point_c")
        fv = fz if isinstance(fz, (int, float)) else None
        if fv is not None and ot and ot["min"] < fv - 0.2:
            add(B, pid, "optimal temperature below the freezing point", f"{ot} / {fz}")


# ------------------------------------------------------------------ footprint, portions, production, field phenology
def xlsx_rows(path):
    import zipfile
    from xlsx_min import read_rows
    return {n: read_rows(path, n) for n in zipfile.ZipFile(path).namelist() if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", n)}


def review_footprint(db):
    B = "footprint"
    rows = xlsx_rows(next((RAW / "su_eatable_life").glob("*.xlsx")))
    val = defaultdict(set)
    for name, rs in rows.items():
        for r in rs:
            label = [str(c).strip() for c in r if isinstance(c, str) and c.strip()]
            nums = {round(number(c), 4) for c in r if c not in (None, "") and number(c) is not None}
            for lb in label:
                val[lb.upper().rstrip("*")] |= nums
    for it in db["items"]:
        n, pid = it["nutrition_and_sustainability"], it["id"]
        f = n.get("environmental_footprint")
        if not f:
            add(B, pid, "no footprint")
            continue
        g = (n.get("reference_portion") or {}).get("grams")
        for k, main, per in (("carbon_reference", "carbon_kg_co2eq_per_kg", "carbon_g_co2eq_per_portion"), ("water_reference", "water_l_per_kg", "water_l_per_portion")):
            r = f.get(k)
            if not r:
                continue
            N[B] += 2
            if "sel_name" in r and not any(abs(r["value"] - x) < 0.0006 * max(1, abs(x)) for x in val.get(r["sel_name"].upper().rstrip("*"), ())):
                add(B, pid, f"{k}: value not found under the entry", f"{r['sel_name']} {r['value']}")
            if f[main] is not None and abs(f[main] - r["value"]) > max(0.006, 0.01 * r["value"]):
                add(B, pid, f"{main} differs from the reference", f"{f[main]} / {r['value']}")
            if g and f.get(per) is not None and f[main] is not None:
                want = f[main] * g * (1 if k[0] == "c" else 0.001)
                if abs(want - f[per]) > max(1.0, 0.03 * want):
                    add(B, pid, f"{per} differs", f"{f[per]} / {want:.1f}")
            if r.get("min") is not None and r.get("max") is not None and not r["min"] <= r["value"] <= r["max"]:
                add(B, pid, f"{k}: value outside its own min-max", f"{r['value']} / {r['min']}-{r['max']}")
        s = f.get("sustainability_rating") or {}
        c, w = f.get("carbon_kg_co2eq_per_kg"), f.get("water_l_per_kg")
        for v, lv, lo, hi, nm in ((c, s.get("carbon_level"), 0.5, 1, "carbon"), (w, s.get("water_level"), 500, 1500, "water")):
            if v is not None and lv and lv != ("low" if v < lo else "medium" if v <= hi else "high"):
                add(B, pid, f"{nm} level", f"{v} -> {lv}")


def review_production(db):
    import csv
    B = "production"
    cfg = load_json(CFG / "production_italy_curated.json")
    with open(next((RAW / "istat_coltivazioni").glob("*.csv")), encoding="utf-8-sig") as fh:
        rows = list(csv.DictReader(fh))
    cols = rows[0].keys()
    crop = next(c for c in cols if "CROP" in c.upper() or "AGRI" in c.upper())
    area = next(c for c in cols if "REF_AREA" in c.upper() or "ITTER" in c.upper())
    meas = next((c for c in cols if "DATA_TYPE" in c.upper() or "TIPO" in c.upper() or "MEASURE" in c.upper()), None)
    tab = defaultdict(float)
    for r in rows:
        if r.get("TIME_PERIOD") == "2025" and r["OBS_VALUE"] and (not meas or r[meas] == "TP_QUIN_EXT"):
            tab[(r[crop], r[area])] += float(r["OBS_VALUE"]) / 10
    macro = {"nord": "ITC ITD ITH".split(), "centro": ["ITE", "ITI", "ITF1"], "sud_isole": ["ITF", "ITG"]}
    regions = {a for _, a in tab if re.fullmatch(r"IT[A-Z]\d", a)}
    for it in db["items"]:
        p, pid = it.get("production_italy"), it["id"]
        if not p:
            continue
        reg = {a: sum(tab[(c, a)] for c in p["istat_crop_codes"]) for a in regions}
        tot = sum(reg.values())
        N[B] += 1 + len(p["regions_share_pct"])
        if abs(tot - p["total_tonnes"]) > max(2, 0.001 * tot):
            add(B, pid, "total tonnes", f"db {p['total_tonnes']} / ISTAT regions {tot:.0f}")
        for a, sh_ in p["regions_share_pct"].items():
            if tot and abs(reg.get(a, 0) / tot * 100 - sh_) > 0.11:
                add(B, pid, "regional share", f"{a} db {sh_} / {reg.get(a, 0) / tot * 100:.2f}")
        if abs(sum(p["macro_area_share_pct"].values()) - 100) > 0.3:
            add(B, pid, "macro-area shares do not add up to 100", p["macro_area_share_pct"])
        ex = 100 * sum(v for a, v in reg.items() if a in ("ITF1",)) / tot if tot else 0
        c = 100 * sum(v for a, v in reg.items() if a[:3] in ("ITE", "ITI")) / tot + ex if tot else 0
        if abs(c - p["macro_area_share_pct"]["centro"]) > 0.15:
            add(B, pid, "Centre share (with Abruzzo)", f"db {p['macro_area_share_pct']['centro']} / {c:.1f}")
        for t in p["top_regions"]:
            if p["regions_share_pct"].get(t["region"]) != t["share_pct"]:
                add(B, pid, "top region share", t)
    if not N[B]:
        add(B, "-", "nothing compared", list(cols))


# ------------------------------------------------------------------ botany
def review_botany(db):
    B = "botany"
    eppo, wfo, gbif = (load_json(RAW / f) for f in ("eppo_cache.json", "wfo_cache.json", "gbif_cache.json"))
    ids = {}
    for c in wfo.values():
        for m in [c.get("match")] + (c.get("candidates") or []):
            if m and m.get("wfo_id"):
                ids[m["wfo_id"]] = m
    gk = {str(g.get("usageKey")): g for g in gbif.values() if isinstance(g, dict)}
    for it in db["items"]:
        b, pid = it["botany"], it["id"]
        sn = re.sub(r"[×x] ", "", b["scientific_name"].replace("×", "× ")).split()
        N[B] += 4
        code = b.get("eppo_code")
        if code:
            nm = eppo.get(f"names|{code}")
            la = [n["fullname"] for n in nm if n["lang_iso"] == "la"] if isinstance(nm, list) else []
            if not la:
                add(B, pid, "EPPO code without saved names", code)
            elif not any(re.sub(r"[×x] ", "", x.replace("×", "× ")).split()[:2] == sn[:2] for x in la):
                add(B, pid, "EPPO Latin names do not contain the scientific name", f"{b['scientific_name']} / {la[:3]}")
        else:
            add(B, pid, "no EPPO code")
        w = b.get("wfo_id")
        if w:
            m = ids.get(w)
            if not m:
                add(B, pid, "WFO id not in the saved answers", w)
            else:
                if re.sub(r"[×x] ", "", m["full_name_plain"].replace("×", "× ")).split()[:2] != sn[:2]:
                    add(B, pid, "WFO name differs", f"{b['scientific_name']} / {m['full_name_plain']}")
                pl = (m.get("placement") or "").split("/")
                fam = [x for x in pl if x.endswith("aceae")]
                if fam and fam[-1] != b["family"]:
                    add(B, pid, "family differs from WFO", f"{b['family']} / {fam[-1]}")
        g = b.get("gbif_key")
        if g and (str(g) not in gk or gk[str(g)]["family"] != b["family"]):
            add(B, pid, "GBIF key or family", f"{g} {b['family']}")
        if not w and not g:
            add(B, pid, "neither WFO nor GBIF")
        if b["genus"] != sn[0]:
            add(B, pid, "genus differs from the scientific name", f"{b['genus']} / {b['scientific_name']}")


# ------------------------------------------------------------------ PDO/PGI, varieties, PAT
def plain(s):
    import unicodedata
    return re.sub(r"[^a-z]", "", unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower())


def review_quality(db):
    B = "quality"
    live = RAW / "eambrosia_live_check.json"
    reg = load_json(live) if live.exists() else load_json(RAW / "eambrosia_it.json")["items"]
    ok = {plain(r["protectedName"]) + r["geographicalIndicatorTypeCode"].lower(): r for r in reg}
    linked = set()
    for it in db["items"]:
        v, pid = it["italian_varieties_and_territories"], it["id"]
        for lb in v.get("dop_igp_labels") or []:
            N[B] += 1
            r = ok.get(plain(lb))
            if not r:
                add(B, pid, "designation not found in the EU register", lb)
            elif r["status"] != "Registrata":
                add(B, pid, "designation not registered", f"{lb}: {r['status']}")
            else:
                linked.add(r["appUniqueId"])
        if bool(v.get("dop_igp_labels")) != bool(v.get("has_dop_igp")):
            add(B, pid, "has_dop_igp flag")
        vs = v.get("varieties_verification") or []
        for x in vs:
            N[B] += 1
            if x["verified"] and not x.get("sources"):
                add(B, pid, "variety verified without a source", x["name"])
        nv = v.get("notable_varieties") or []
        if {x["name"] for x in vs if x["verified"]} != set(nv):
            add(B, pid, "notable varieties and verified ones differ", sorted({x["name"] for x in vs if x["verified"]} ^ set(nv)))
    left = [f"{r['protectedName']} {r['geographicalIndicatorTypeCode']}" for r in reg if r["status"] == "Registrata"
            and (r.get("productCategory") or "").startswith("Classe 1.6") and r["appUniqueId"] not in linked]
    add(B, "-", "registered class 1.6 designations not linked to any product", left)
    nocat = [f"{r['protectedName']} {r['geographicalIndicatorTypeCode']} ({r['registrationDate']})" for r in reg if r["status"] == "Registrata"
             and not r.get("productCategory") and r["qualityProductType"] == "Cibo" and r["appUniqueId"] not in linked]
    add(B, "-", "registered food designations without a category (to read by hand)", nocat)
    from enrich_pat import load as pat_load
    pats = {(p["name"].lower(), p["region"]) for p in pat_load()}          # the app shows the names in Title Case
    seen = Counter()
    for it in db["items"]:
        t = it["nutrition_and_sustainability"].get("traditional_products_pat") or {}
        ps = [(p["name"], p["region"]) for p in t.get("products", [])]
        N[B] += len(ps)
        for p in ps:
            seen[p] += 1
            if (p[0].lower(), p[1]) not in pats:
                add(B, it["id"], "PAT not in the national list", p)
        if t.get("count") != len(ps) or sorted({r for _, r in ps}) != sorted(t.get("regions") or []):
            add(B, it["id"], "PAT count or regions", t.get("count"))
    add(B, "-", "PAT entries linked / in the list", f"{len(seen)} / {len(pats)}")


# ------------------------------------------------------------------ bioactive compounds
def review_bioactives(db):
    import csv
    B = "bioactives"
    fdc = fdc_all()
    d = RAW / "usda_flavonoids"
    rd = lambda n: list(csv.DictReader(open(d / n, encoding="utf-8-sig")))  # noqa: E731
    cls = {r["Nutr_no"]: r["Flav_Class"] for r in rd("NUTR_DEF.csv")}
    flav = defaultdict(lambda: defaultdict(float))
    for r in rd("FLAV_DAT.csv"):
        if r["Flav_Val"]:
            flav[r["NDB_No"].zfill(5)][cls.get(r["Nutr_no"], "")] += float(r["Flav_Val"])
    key = {"Lycopene": "337", "Lutein + Zeaxanthin": "338", "Alpha-carotene": "322", "Beta-cryptoxanthin": "334", "Beta-carotene": "321"}
    fk = {"Anthocyanins": "Anthocyanidins", "Flavonols": "Flavonols", "Flavones": "Flavones", "Flavanones": "Flavanones", "Flavan-3-ols (Catechins)": "Flavan-3-ols"}
    pe = [r for rs in xlsx_rows(next((RAW / "phenol_explorer").glob("*.xlsx"))).values() for r in rs]
    foods = defaultdict(set)
    for r in pe:
        for c in r:
            if isinstance(c, str) and number(c) is None and c.strip():
                foods[c.strip()] |= {round(number(x), 3) for x in r if x not in (None, "") and number(x) is not None}
    from enrich_bioactives import FDC
    for it in db["items"]:
        pid, sc = it["id"], it["sources_by_topic"]["source_codes"]
        f = FDC.get(pid)
        f = f[0] if isinstance(f, tuple) else f
        for x in it["nutrition_and_sustainability"]["bioactive_compounds"]:
            N[B] += 1
            if x["source"] == "usda_fdc":
                v = (fdc.get(str(f)) or {}).get(key[x["name_en"]])
                if v is None or abs(v - x["amount"]) > 0.01:
                    add(B, pid, "carotenoid differs from FDC", f"{x['name_en']} db {x['amount']} / {v} (fdc {f})")
            elif x["source"] == "bda_ieo":                      # beta-carotene equivalents against the raw BDA-IEO sheet
                raw = load_json(RAW / "bda" / f"{sc['bda_ieo']}.json")["raw_components"]
                v = [number(c.get("valore")) for fam in raw for c in fam.get("components", []) if re.match("[ßβ]-carotene", c.get("dscomp", "").strip())]
                if x["amount"] not in v:
                    add(B, pid, "beta-carotene differs from BDA-IEO", f"db {x['amount']} / {v}")
            elif x["source"] == "usda_flavonoids":
                m = re.search(r"NDB (\d+)", x["source_food"])
                v = flav[m.group(1).zfill(5)].get(fk[x["name_en"]], 0)
                if abs(v - x["amount"]) > max(0.051, 0.005 * v):
                    add(B, pid, "flavonoid class differs", f"{x['name_en']} db {x['amount']} / {v:.2f}")
            elif x["source"] == "phenol_explorer":
                sf = x["source_food"].replace(" [approx]", "")
                if sf not in foods:
                    add(B, pid, "food not found in Phenol-Explorer", x["source_food"])
                elif x["name_en"] == "Total Polyphenols" and not any(abs(v - x["amount"]) <= max(0.6, 0.006 * v) for v in foods[sf]):
                    add(B, pid, "total polyphenols not found in the source row", f"{x['source_food']} {x['amount']}")
        n = it["nutrition_and_sustainability"]
        if not n["bioactive_compounds"]:
            add(B, pid, "no bioactive compound", (sc.get("usda_fdc") or {}).get("fdc_id"))


# ------------------------------------------------------------------ images
def review_images(db):
    from PIL import Image
    B = "images"
    meta = load_json(DATA.parent / "assets" / "images" / "_metadata.json")
    link = load_json(RAW / "link_check.json") if (RAW / "link_check.json").exists() else {}
    src = defaultdict(list)
    for it in db["items"]:
        im, pid = it["images"], it["id"]
        det = {x["filename"]: x for x in im.get("image_details") or []}
        if set(im["gallery"]) != set(det) or (im["gallery"] and im["primary"] not in im["gallery"]):
            add(B, pid, "gallery, details or primary do not match")
        for fn, x in det.items():
            N[B] += 1
            p = DATA.parent / "assets" / "images" / fn
            if not p.exists():
                add(B, pid, "file missing", fn)
                continue
            with Image.open(p) as i:
                if i.size != (x["width"], x["height"]):
                    add(B, pid, "size differs from the metadata", f"{fn} {i.size} / {x['width']}x{x['height']}")
            m = meta.get(fn)
            if not m:
                add(B, pid, "not in _metadata.json", fn)
            elif any(m.get(k) != x.get(k) for k in ("author", "license", "source_url", "license_url")):
                add(B, pid, "database and _metadata.json differ", fn)
            if x.get("source_url"):
                src[x["source_url"]].append(fn)
            lic, url = x.get("license") or "", x.get("license_url") or ""
            mm = re.search(r"licenses/([a-z-]+)/(\d\.\d)", url)
            if mm and lic.upper().startswith("CC BY") and not lic.lower().startswith(f"cc {mm.group(1)} {mm.group(2)}"):
                add(B, pid, "licence name and licence URL disagree", f"{fn} {lic} / {url}")
            if re.search(r"(?i)\b(nc|nd)\b", lic.replace("-", " ")):
                add(B, pid, "non-commercial or no-derivatives licence", f"{fn} {lic}")
            r = link.get(x.get("source_url") or "")
            if r and r.get("license") and plain(r["license"]) != plain(lic):
                add(B, pid, "licence differs from Wikimedia Commons today", f"{fn} {lic} / {r['license']}")
            if (x.get("author") or "Unknown") == "Unknown" and x.get("provider") != "user":
                add(B, pid, "author unknown", fn)
        if len(det) < 3:
            add(B, pid, "fewer than 3 photos", len(det))
    for u, fs in src.items():
        if len(fs) > 1:
            add(B, "-", "same source photo used more than once", f"{fs}")


# ------------------------------------------------------------------ texts
def walk(o, path=""):
    if isinstance(o, dict):
        if set(o) == {"it", "en"} and isinstance(o["it"], str) and isinstance(o["en"], str):
            yield path, o["it"], o["en"]
            return
        for k, v in o.items():
            yield from walk(v, f"{path}.{k}" if path else k)
    elif isinstance(o, list):
        for i, v in enumerate(o):
            yield from walk(v, f"{path}[{i}]")


def nums(s):
    s = re.sub(r"https?://\S+", "", s)
    s = re.sub(r"(?<=\d)\.(?=\d{3}\b)|(?<=\d),(?=\d{3}\b)", "", s)
    return Counter(x.replace(",", ".").rstrip(".") for x in re.findall(r"\d+(?:[.,]\d+)?", s))


IT_WORDS = re.compile(r"(?i)\b(della|delle|degli|sono|anche|perch\u00e9|oppure|con|nella|stagione|raccolta|prodotto|fonte|voce|mesi)\b")
EN_WORDS = re.compile(r"(?i)\b(the|with|and|from|season|harvest|source|months|which|keep)\b")


def review_texts(db):
    B = "texts"
    skip = ("data_completeness", "traditional_products_pat")
    for it in db["items"] + [{"id": "METADATA", **db["metadata"]}]:
        for path, a, b in walk({k: v for k, v in it.items() if k not in skip}):
            N[B] += 1
            if not a.strip() or not b.strip():
                add(B, it["id"], "empty side", path)
                continue
            if nums(a) != nums(b):
                add(B, it["id"], "numbers differ between IT and EN", f"{path}: {dict(nums(a) - nums(b))} / {dict(nums(b) - nums(a))}")
            if len(IT_WORDS.findall(b)) >= 2:
                add(B, it["id"], "Italian words in the English text", f"{path}: {b[:120]}")
            if len(EN_WORDS.findall(a)) >= 3:
                add(B, it["id"], "English words in the Italian text", f"{path}: {a[:120]}")
            if re.search(r"\d\.\d", re.sub(r"https?://\S+|\d+\.\d+\.\d+|(?i:rev\.|release|v)\s*\d+\.\d+|10\.\d{4}\S*", "", a)) and not re.search(r"\d\.\d{3}\b", a):
                add(B, it["id"], "decimal point in the Italian text", f"{path}: {re.findall(r'.{0,25}[0-9][.][0-9].{0,12}', a)[:2]}")
            if re.search(r"(?i)\balimento|\balimenti\b", a) and not re.search(r"(?i)origine animale|composizione degli alimenti|alimenti e nutrizione|sicurezza degli alimenti", a):
                add(B, it["id"], "word 'alimento'", f"{path}: {a[:110]}")
            if re.search(r"(?i)\bfoods?\b", b) and not re.search(r"(?i)food ?(data|keeper|safety|and|agri|composition|information|fact|print|standards)|slow food|agri-food|usda|animal|efsa|eufic|foodkeeper", b):
                add(B, it["id"], "word 'food'", f"{path}: {b[:110]}")
            if a[:1].islower() or b[:1].islower():
                add(B, it["id"], "starts in lower case", f"{path}: {a[:50]} / {b[:50]}")


# ------------------------------------------------------------------ metadata, sources, app copy
def review_metadata(db):
    B = "metadata"
    m = db["metadata"]
    src = {s["key"]: s for s in m["official_sources"]}
    used = Counter()
    for it in db["items"]:
        for s in it["sources_by_topic"]["sources_used"]:
            used[s["source_key"]] += 1
            if s["source_key"] not in src:
                add(B, it["id"], "source not in the catalogue", s["source_key"])
        txt = json.dumps({k: v for k, v in it.items() if k != "data_completeness"}, ensure_ascii=False)
        for k in set(re.findall(r'"source(?:_key)?": "([a-z][a-z0-9_]+)"', txt)) - set(src):
            add(B, "-", "source code not in the catalogue", f"{k} ({it['id']})")
        for h in it.get("help_refs") or []:
            N[B] += 1
            if h["glossary_id"] not in m["glossary"]:
                add(B, it["id"], "help_ref to a missing glossary entry", h["glossary_id"])
        dc = it["data_completeness"]
        for f in dc["missing_fields"]:
            v = it
            for p in f.split("."):
                v = v.get(p) if isinstance(v, dict) else None
            if v not in (None, [], {}):
                add(B, it["id"], "listed as missing but filled", f)
            N[B] += 1
    rest = json.dumps({k: v for k, v in m.items() if k != "official_sources"}, ensure_ascii=False)
    for k, s in src.items():
        N[B] += 1
        if not used[k]:
            add(B, "-", "source not linked to any product", f"{k}: {'cited in the metadata' if k in rest or s['url'] in rest else 'NOT cited anywhere'}")
        for f in ("access", "license_note"):
            if IT_WORDS.search(s.get(f) or "") or re.search(r"(?i)scaricat|licenza|riuso|gratuit|dati |uso ", s.get(f) or ""):
                add(B, "-", "Italian text in an internal field of a source", f"{k}.{f}: {s[f][:140]}")
        for f in ("access", "license_note", "description", "authority"):
            if not s.get(f):
                add(B, "-", "source field missing", f"{k}.{f}")
    for g, e in m["glossary"].items():
        for s in e.get("sources") or []:
            if s.get("source_key") and s["source_key"] not in src:
                add(B, "-", "glossary cites an unknown source", f"{g} {s['source_key']}")
    a = DATA.parent.parent / "app" / "assets" / "data"
    for f in ("ui_copy.json", "ui_config.json"):
        if (a / f).exists() and (a / f).read_bytes() != (DATA / f).read_bytes():
            add(B, "-", "app copy differs", f)
    if (a / "database.json").exists():
        app, raw = json.loads((a / "database.json").read_text(encoding="utf-8")), load_json(DATA / "database.json", raw=True)
        for it in raw["items"]:
            it.pop("data_completeness", None)
        if [i["id"] for i in app["items"]] != [i["id"] for i in raw["items"]]:
            add(B, "-", "app database: products or their order differ")
        N[B] += len(raw["items"])
        dif = [x["id"] for x, y in zip(raw["items"], app["items"]) if {k: x[k] for k in y if k in x} != y]
        if dif:
            add(B, "-", "app database differs from the source", f"{len(dif)} {dif[:5]}")


BLOCKS = {"nutrition": review_nutrition, "seasonality": review_seasonality, "storage": review_storage,
          "footprint": review_footprint, "production": review_production, "botany": review_botany, "quality": review_quality,
          "bioactives": review_bioactives, "images": review_images, "texts": review_texts, "metadata": review_metadata}


def main():
    db = load_json(DATA / "database.json")
    for b in sys.argv[1:] or list(BLOCKS):
        BLOCKS[b](db)
        print(f"\n===== {b}: {N[b]} values compared, {len(F[b])} findings")
        for check, n in Counter(x["check"] for x in F[b]).most_common():
            ex = [x for x in F[b] if x["check"] == check]
            print(f"  [{n}] {check}: " + "; ".join(f"{x['product']} {x['detail']}" for x in ex[:12]))
    old = json.loads((RAW / "review_findings.json").read_text(encoding="utf-8")) if (RAW / "review_findings.json").exists() else {}
    (RAW / "review_findings.json").write_text(json.dumps({**old, **F}, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
