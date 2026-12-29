"""Seasonality state "from_storage" (Da Conservazione / From Storage), user decision of 2026-12-10.

Months in which a product is still available after its harvest only because it keeps (cellar, fruit store, cold
room, dried) get one state, the same in Italy and in the EU zones. Harvest months keep primizie / in_season /
peak_season / end_of_season, so end_of_season now means only the last harvests.

- Italy (seasonality.italy_macro_areas.* and italy_national, products in apply_seasonality_curve.STORAGE):
  1. curves computed by the database rule (curve_basis not empty and not "Curva dal voto") are recomputed with the
     final harvest months (apply_seasonality_curve.curve): the early curve ran before apply_pending_verification.py
     corrected the harvest calendar (durum wheat, barley, emmer, rice had a peak before their harvest);
  2. a positive month outside the harvest months of that area becomes from_storage if, walking back month by month,
     a harvest month is reached before an off-season month (so an early-season month after a gap stays primizie);
  3. voted peaks (all sources agree, curve_basis empty or "Curva dal voto") stay peak_season (kiwi, pear: user choice).
  Areas without harvest months are left unchanged. italy_national uses the harvest months of all areas.
- EU zones (EUFIC cells only, products with EUFIC "(stored)" data): an end_of_season or primizie month becomes
  from_storage where the zone's fresh share is < 0.5 and the stored share is > 0 and >= the fresh share (user's
  "alternative" rule). Smoothing (user choice): a run of storage months is kept if it is at least 2 months long, or
  if its single month is followed by an off-season month (tail of the season); otherwise it stays as it was.
  Only products the database already treats as storable (STORAGE, EU_STORED) are considered.
- Mediterranean zone derived from Southern Italy (enrich_zone_gaps.py): the Italian rule with the sud_isole harvest
  months; the "≈" estimates are recomputed (estimate_zone_gaps.py).
- Harvest months (user decision of 2026-12-10, estimated curves only; voted curves are left as they are):
  - produce eaten dried (DRY: cereals, dried pulses, nuts, carob) has no peak: peak months and the harvest months
    become in_season, because the dried product does not change from month to month and a single harvest source
    cannot give a peak (README: a peak needs at least 2 agreeing sources);
  - other storage produce: when a harvest run lasts at least 3 months, its last month becomes end_of_season
    ("Fine Stagione (Ultime raccolte)") instead of peak_season, before the storage months.
Series that already contain from_storage are skipped by the storage rule, and the harvest-month pass is idempotent,
so a second run changes nothing.
Usage:  python scripts/apply_storage_state.py [--write]   (after apply_storage_availability_notes.py; without
        --write it only prints the changes)
"""
import json
import sys

from apply_seasonality_curve import AREAS, POS, STORAGE, curve
from apply_storage_availability_notes import EU_STORED
from common import CONFIG, DATA, RAW, load_json, save_json
from enrich_seasonality import ZONES, eufic_country_table

C = "from_storage"
LETTER = {"in_season": "S", "peak_season": "P", "primizie": "p", "end_of_season": "e", "out_of_season": ".", C: "C",
          "not_applicable": "-"}


# Produce eaten dried: no peak (user decision of 2026-12-10)
DRY = {"farro_emmer", "orzo_barley", "grano_duro_durum_wheat", "riso_rice", "grano_saraceno_buckwheat", "avena_oat",
       "cece_chickpea", "lenticchia_lentil", "cicerchia_grass_pea", "fagiolo_bean", "arachide_peanut",
       "nocciola_hazelnut", "noce_walnut", "mandorla_almond", "pistacchio_pistachio", "carruba_carob"}
BASIS_DRY = (" Prodotto consumato secco: nessun picco, i mesi di raccolta sono «di stagione».",
             " Produce eaten dried: no peak, the harvest months are \"in season\".")
BASIS_LAST = (" Ultimo mese di una raccolta di almeno 3 mesi: fine stagione (ultime raccolte).",
              " Last month of a harvest of at least 3 months: end of season (last harvests).")
METHOD_ADD = (" Prodotti consumati secchi (cereali, legumi secchi, frutta a guscio, carruba): nessun picco, i mesi di "
              "raccolta sono «di stagione». Altri prodotti da conservazione: se la raccolta dura almeno 3 mesi, "
              "l'ultimo mese è «fine stagione (ultime raccolte)»; i mesi successivi sono «da conservazione».",
              " Produce eaten dried (cereals, dried pulses, nuts, carob): no peak, the harvest months are \"in season\". "
              "Other storage produce: if the harvest lasts at least 3 months, its last month is \"end of season (last "
              "harvests)\"; the following months are \"from storage\".")
# Hazelnut: the source says the nuts must be dried after harvest (not eaten fresh)
OLD_RULE = ("Resa: frutto fresco; secco si conserva tutto l'anno.", "Rendering: fresh nuts; dried ones keep all year.")
NEW_RULE = ("Resa: dopo la raccolta va essiccata; secca si conserva tutto l'anno.",
            "Rendering: it must be dried after harvest; dried, it keeps all year.")


def harvest_runs(hv):
    """Runs of consecutive harvest months (0-based, circular)."""
    hs = sorted(m - 1 for m in hv)
    if len(hs) == 12:
        return [hs]
    runs = []
    for m in hs:
        if (m - 1) % 12 in hs:
            continue
        r = [m]
        while (r[-1] + 1) % 12 in hs:
            r.append((r[-1] + 1) % 12)
        runs.append(r)
    return runs


def harvest_pass(iid, s, cal):
    """Harvest-month states for estimated Italian curves; returns (changes, kinds)."""
    if iid not in STORAGE or voted(s):
        return [], set()
    changes, kinds = [], set()
    ita = s.get("italy_macro_areas") or {}
    series = [(a, ita.get(a), set((cal.get(a) or {}).get("harvest_months") or [])) for a in AREAS]
    series.append(("national", s.get("italy_national"), {m for _, _, h in series for m in h}))
    for a, v, hv in series:
        if not v or len(v) != 12:
            continue
        new = list(v)
        if iid in DRY:
            for m in range(12):
                if v[m] == "peak_season" or (v[m] in POS and (m + 1) in hv):
                    new[m] = "in_season"
            kind = "dry"
        else:
            for r in harvest_runs(hv):
                last = r[-1]
                if len(r) >= 3 and v[last] == "peak_season" and v[(last + 1) % 12] not in POS:
                    new[last] = "end_of_season"
            kind = "last"
        if new != v:
            changes.append(f"  IT {a:10} {show(v)} -> {show(new)}  harvest {sorted(hv)}  ({kind})")
            kinds.add(kind)
            if a == "national":
                s["italy_national"] = new
            else:
                ita[a] = new
    if iid in DRY and not changes and any(x == "peak_season" for _, v, _ in series if v for x in v):
        kinds.add("dry")
    return changes, kinds


def add_basis(s, add):
    cb = s.get("curve_basis")
    if cb and add[0].strip() not in cb.get("it", ""):
        cb["it"] = cb["it"].rstrip() + add[0]
        cb["en"] = (cb.get("en") or "").rstrip() + add[1]


def show(v):
    return "".join(LETTER.get(x, "?") for x in v)


def voted(s):
    cb = (s.get("curve_basis") or {}).get("it", "")
    return not cb or cb.startswith("Curva dal voto")


def storage_series(v, hv, keep_peaks):
    """Italian series -> storage months after the harvest become from_storage."""
    new = list(v)
    for m in range(12):
        if v[m] not in POS or (m + 1) in hv or (keep_peaks and v[m] == "peak_season"):
            continue
        j = m - 1
        for _ in range(11):
            if (j % 12) + 1 in hv:
                new[m] = C
                break
            if v[j % 12] not in POS:
                break
            j -= 1
    return new


def smooth(cand, v):
    """Keeps storage runs of >= 2 months, or a single month followed by an off-season month."""
    keep = set()
    seen = set()
    for m in sorted(cand):
        if m in seen:
            continue
        start = m
        while (start - 1) % 12 in cand and (start - 1) % 12 != m:
            start = (start - 1) % 12
        block, k = [], start
        while k in cand and k not in block:
            block.append(k)
            k = (k + 1) % 12
        seen.update(block)
        if len(block) >= 2 or v[(block[-1] + 1) % 12] == "out_of_season":
            keep.update(block)
    return keep


# Legend entries in metadata.seasonality_states_legend (texts approved by the user, 2026-12-10)
LEGEND = {
    "from_storage": {"it": "Da Conservazione (Prodotto raccolto di stagione e conservato a lungo)",
                     "en": "From Storage (Produce harvested in season and kept for a long time)",
                     "color_hex": "#8D6E63", "ui_label": {"it": "Da Conservazione", "en": "From Storage"}},
    "end_of_season": {"it": "Fine Stagione (Ultime raccolte)", "en": "End of Season (Last harvests)",
                      "color_hex": "#E0A800", "ui_label": {"it": "Fine Stagione", "en": "End of Season"}},
}


def main():
    write = "--write" in sys.argv
    db = load_json(DATA / "database.json")
    idx = {i["id"]: i for i in load_json(DATA / "items_index.json")["items"]}
    eufic = load_json(RAW / "eufic_fvlist.json")
    zmap = load_json(CONFIG / "eufic_zone_map.json")["countries"]
    stats = {"italy_series": 0, "national": 0, "zone_cells": 0, "med_derived": 0}
    for it in db["items"]:
        iid, s = it["id"], it["seasonality"]
        changes = []
        before = json.dumps([s.get("italy_macro_areas"), s.get("italy_national")])
        stats_before = dict(stats)
        # ---------------- Italy
        if iid in STORAGE:
            cal = it.get("agricultural_calendar_italy") or {}
            ita = s.get("italy_macro_areas") or {}
            keep_peaks = voted(s)
            all_hv = set()
            for a in AREAS:
                v = ita.get(a)
                hv = set((cal.get(a) or {}).get("harvest_months") or [])
                all_hv |= hv
                if not v or len(v) != 12 or not hv or C in v or all(x == "not_applicable" for x in v):
                    continue
                base = v if keep_peaks else curve(v, sorted(hv), True)
                new = storage_series(base, hv, keep_peaks)
                if new != v:
                    changes.append(f"  IT {a:10} {show(v)} -> {show(new)}  harvest {sorted(hv)}")
                    ita[a] = new
                    stats["italy_series"] += 1
            nat = s.get("italy_national")
            if nat and len(nat) == 12 and all_hv and C not in nat:
                base = nat if keep_peaks else curve(nat, sorted(all_hv), True)
                new = storage_series(base, all_hv, keep_peaks)
                if new != nat:
                    changes.append(f"  IT national   {show(nat)} -> {show(new)}  harvest {sorted(all_hv)}")
                    s["italy_national"] = new
                    stats["national"] += 1
        # ---------------- EU zones (EUFIC)
        keys = idx.get(iid, {}).get("sources", {}).get("eufic_keys", [])
        if (iid in STORAGE or iid in EU_STORED) and any("(stored)" in k for k in keys):
            fresh, stored = eufic_country_table(keys, eufic)
            src = s.get("eufic_zone_sources") or {}
            for z in ZONES:
                v = s["eufic_climatic_zones"].get(z)
                if not v or C in v or (src.get(z) or {}).get("source") != "eufic_map":
                    continue
                cs = [c for c, d in zmap.items() if d["zone"] == z and (c in fresh or c in stored)]
                if not cs:
                    continue
                sc = [sum(fresh.get(c, [False] * 12)[m] for c in cs) / len(cs) for m in range(12)]
                st = [sum(stored.get(c, [False] * 12)[m] for c in cs) / len(cs) for m in range(12)]
                cand = {m for m in range(12) if v[m] in ("end_of_season", "primizie") and sc[m] < 0.5 and 0 < st[m] and st[m] >= sc[m]}
                keep = smooth(cand, v)
                if keep:
                    new = [C if m in keep else v[m] for m in range(12)]
                    changes.append(f"  EU {z:10} {show(v)} -> {show(new)}")
                    s["eufic_climatic_zones"][z] = new
                    stats["zone_cells"] += 1
        # ---------------- Mediterranean derived from Southern Italy: same storage rule, Southern harvest months
        src = s.get("eufic_zone_sources") or {}
        med = s["eufic_climatic_zones"].get("mediterranean")
        hv = set(((it.get("agricultural_calendar_italy") or {}).get("sud_isole") or {}).get("harvest_months") or [])
        if iid in STORAGE and hv and med and C not in med and (src.get("mediterranean") or {}).get("source") == "derived_italy_sud_isole":
            new = storage_series(med, hv, voted(s))
            if new != med:
                changes.append(f"  EU mediterranean (derived) {show(med)} -> {show(new)}")
                s["eufic_climatic_zones"]["mediterranean"] = new
                stats["med_derived"] += 1
        # ---------------- harvest months: no peak for dried produce, last harvests as end of season
        hc, kinds = harvest_pass(iid, s, it.get("agricultural_calendar_italy") or {})
        changes += hc
        stats["harvest_series"] = stats.get("harvest_series", 0) + len(hc)
        if json.dumps([s.get("italy_macro_areas"), s.get("italy_national")]) == before:
            # net result unchanged (the storage rule recomputes estimated peaks, the harvest pass removes them again)
            for k in ("italy_series", "national", "harvest_series"):
                stats[k] = stats_before.get(k, 0)
            changes = [c for c in changes if not c.startswith("  IT")]
        if iid in DRY and iid in STORAGE and not voted(s):
            add_basis(s, BASIS_DRY)
        if "last" in kinds:
            add_basis(s, BASIS_LAST)
        dn = s.get("derivation_notes") or {}
        if OLD_RULE[0] in (dn.get("it") or ""):
            dn["it"] = dn["it"].replace(OLD_RULE[0], NEW_RULE[0])
            dn["en"] = (dn.get("en") or "").replace(OLD_RULE[1], NEW_RULE[1])
            changes.append("  derivation note: hazelnut must be dried after harvest")
        if changes:
            print(iid)
            print("\n".join(changes))
    method = db["metadata"].get("seasonality_curve_method")
    if method and METHOD_ADD[0].strip() not in method["it"]:
        method["it"] = method["it"].rstrip() + METHOD_ADD[0]
        method["en"] = method["en"].rstrip() + METHOD_ADD[1]
        print("seasonality_curve_method: harvest-month rule added")
    # ---------------- legend (metadata): new state, and end_of_season now means only the last harvests
    leg = db["metadata"]["seasonality_states_legend"]
    for k, v in LEGEND.items():
        entry = leg.setdefault(k, {})
        if any(entry.get(f) != x for f, x in v.items()):
            print(f"legend {k}: {entry.get('it')} -> {v['it']}")
            entry.update(v)
    print(stats)
    if write:
        save_json(DATA / "database.json", db)
        import estimate_zone_gaps
        estimate_zone_gaps.main()
    else:
        print("dry run: nothing written (use --write)")


if __name__ == "__main__":
    main()
