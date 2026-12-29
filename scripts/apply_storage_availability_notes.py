"""Rewrites seasonality.availability_note (long-keeping produce) from the final growing calendar (user decision of 2026-12-10).

apply_seasonality_curve.py writes the note early in the pipeline, before apply_pending_verification.py fixes the
harvest months: some notes ended up with stale ranges (e.g. pear "harvested in Jan-Dec"). This step runs after it and:
- Italian note, for apply_seasonality_curve.STORAGE: "Harvested in <months of agricultural_calendar_italy>; ...".
  Fruit kept in cold stores (COLD) gets its own wording, with the temperature already sourced in
  ripening_and_storage.storage_instructions (USDA HB66); the others keep the natural-keeping wording;
- the European-zones sentence was dropped on 2026-12-10: storage months are now the state from_storage
  (apply_storage_state.py); EU_STORED stays here as the list of storable produce for the EU zones.
Usage:  python scripts/apply_storage_availability_notes.py   (after apply_pending_verification.py)
"""
from apply_seasonality_curve import STORAGE, harvest_phrase
from common import DATA, load_json, save_json

AREAS = ("nord", "centro", "sud_isole")
COLD = {  # cold-store fruit -> temperature and keeping time as written in its storage instructions (USDA HB66)
    "mela_apple": ("a circa 0 °C", "at about 0 °C", "molti mesi", "many months"),
    "pera_pear": ("a circa -1 °C", "at about -1 °C", "molti mesi", "many months"),
    "kiwi_kiwifruit": ("", "", "molti mesi", "many months"),
    "mela_cotogna_quince": ("a circa 0 °C", "at about 0 °C", "2-3 mesi", "2-3 months"),   # HB66: 2-3 months
}
# EUFIC '(stored)' products that keep for months (storage months confirmed by the Verbraucherzentrale calendar
# or in STORAGE); short-lived produce flagged '(stored)' by EUFIC (tomato, cucumber, zucchini...) is left out.
EU_STORED = {"aglio_garlic", "cipolla_invernale_winter_onion", "patata_potato", "patata_dolce_sweet_potato", "zucca_pumpkin",
             "mela_apple", "pera_pear", "mela_cotogna_quince", "carota_carrot", "barbabietola_beetroot",
             "cavolo_cappuccio_cabbage", "cavolo_verza_savoy_cabbage", "cavolo_rosso_red_cabbage", "cavolo_cinese_chinese_cabbage",
             "sedano_rapa_celeriac", "pastinaca_parsnip", "navone_swede", "scorzonera_black_salsify", "rapa_turnip"}


# How each product keeps (user-approved drafts of 2026-12-10, checked against the item's own storage data:
# storage_instructions, USDA FoodKeeper / HB66 shelf life and temperatures; unsupported details dropped)
KEEPING = {
    "avena_oat": ('Si conserva a lungo in chicchi secchi, in un magazzino asciutto.',
                 'It keeps for a long time as dry grain, in a dry store.'),
    "farro_emmer": ('Si conserva a lungo in chicchi secchi, in un magazzino asciutto.',
                   'It keeps for a long time as dry grain, in a dry store.'),
    "grano_duro_durum_wheat": ('Si conserva a lungo in chicchi secchi, in un magazzino asciutto.',
                              'It keeps for a long time as dry grain, in a dry store.'),
    "orzo_barley": ('Si conserva a lungo in chicchi secchi, in un magazzino asciutto.',
                   'It keeps for a long time as dry grain, in a dry store.'),
    "riso_rice": ('Si conserva a lungo in chicchi secchi, in un magazzino asciutto.',
                 'It keeps for a long time as dry grain, in a dry store.'),
    "grano_saraceno_buckwheat": ('Si conserva in chicchi secchi, in un luogo fresco e asciutto.',
                                'It keeps as dry grain, in a cool, dry place.'),
    "cece_chickpea": ('Si conserva a lungo come legume secco, in un luogo asciutto.',
                     'It keeps for a long time as a dried pulse, in a dry place.'),
    "cicerchia_grass_pea": ('Si conserva a lungo come legume secco, in un luogo asciutto.',
                           'It keeps for a long time as a dried pulse, in a dry place.'),
    "fagiolo_bean": ('Si conserva a lungo come legume secco, in un luogo asciutto.',
                    'It keeps for a long time as a dried pulse, in a dry place.'),
    "lenticchia_lentil": ('Si conserva a lungo come legume secco, in un luogo asciutto.',
                         'It keeps for a long time as a dried pulse, in a dry place.'),
    "nocciola_hazelnut": ('Si conserva a lungo secca nel guscio, in un luogo fresco e asciutto.',
                         'It keeps for a long time dried in its shell, in a cool, dry place.'),
    "noce_walnut": ('Si conserva a lungo secca nel guscio, in un luogo fresco e asciutto.',
                   'It keeps for a long time dried in its shell, in a cool, dry place.'),
    "mandorla_almond": ('Si conserva secca, in un barattolo chiuso in un luogo fresco e asciutto.',
                       'It keeps dried, in a closed jar in a cool, dry place.'),
    "pistacchio_pistachio": ('Si conserva secco, in un barattolo chiuso in un luogo fresco e asciutto.',
                            'It keeps dried, in a closed jar in a cool, dry place.'),
    "arachide_peanut": ('Si conserva a lungo secca nel guscio, in un luogo fresco e asciutto.',
                       'It keeps for a long time dried in its shell, in a cool, dry place.'),
    "carruba_carob": ('Si conserva in un luogo fresco e asciutto.',
                     'It keeps in a cool, dry place.'),
    "castagna_chestnut": ('Si conserva in cella frigorifera tra -1 e 0 °C, oppure congelata.',
                         'It keeps in cold storage at -1 to 0 °C, or frozen.'),
    "aglio_garlic": ('Ben essiccato, si conserva 3-4 mesi in un luogo fresco, asciutto e ventilato, e oltre 9 mesi in cella frigorifera tra -1 e 0 °C.',
                    'Well cured, it keeps 3-4 months in a cool, dry, ventilated place, and over 9 months in cold storage at -1 to 0 °C.'),
    "cipolla_estiva_summer_onion": ('Si conserva a lungo in un luogo fresco, asciutto e ventilato.',
                                   'It keeps for a long time in a cool, dry, ventilated place.'),
    "cipolla_invernale_winter_onion": ('Si conserva a lungo in un luogo fresco, asciutto e ventilato.',
                                      'It keeps for a long time in a cool, dry, ventilated place.'),
    "scalogno_shallot": ('Si conserva a lungo in un luogo fresco, asciutto e ventilato.',
                        'It keeps for a long time in a cool, dry, ventilated place.'),
    "patata_potato": ('Si conserva per mesi in un magazzino fresco e buio, al riparo dalla luce.',
                     'It keeps for months in a cool, dark store, away from light.'),
    "patata_dolce_sweet_potato": ('Si conserva in un luogo fresco e asciutto, mai sotto i 13 °C.',
                                 'It keeps in a cool, dry place, never below 13 °C.'),
    "zucca_pumpkin": ('Si conserva intera, in un luogo asciutto e ventilato a circa 12-15 °C.',
                     'It keeps whole, in a dry, ventilated place at about 12-15 °C.'),
}


FRESH = {  # nuts also eaten fresh, before the dry harvest (owner's decision of 2026-12-29; months: apply_expansions.FRESH_NUTS)
    "mandorla_almond": ("Fresca da giugno ad agosto.", "Fresh from June to August."),
    "nocciola_hazelnut": ("Fresca tra giugno e luglio.", "Fresh between June and July."),
}


PEAK_NOTE = {  # voted peaks kept after the harvest (user decision of 2026-12-10, wording approved by the user)
    "kiwi_kiwifruit": ("Il picco della stagione è indicato tra dicembre e febbraio anche se sono mesi dopo la raccolta: il kiwi si raccoglie ancora duro e matura in cella frigorifera, quindi in quei mesi tutte le fonti lo indicano come migliore a livello di maturazione e quindi al picco.",
                       "The peak of the season is shown between December and February even though these months come after the harvest: kiwifruit is picked still hard and ripens in cold storage, so in those months all sources list it as at its best ripeness and therefore at its peak."),
    "pera_pear": ("Il picco della stagione è indicato tra novembre e dicembre anche se sono mesi dopo la raccolta: le pere si raccolgono ancora sode e completano la maturazione in cella frigorifera, quindi in quei mesi tutte le fonti le indicano come migliori a livello di maturazione e quindi al picco.",
                  "The peak of the season is shown between November and December even though these months come after the harvest: pears are picked still firm and finish ripening in cold storage, so in those months all sources list them as at their best ripeness and therefore at their peak."),
}


def italy_note(iid, hv, varies=False):
    """Short note (approved 2026-12-10): "Harvested <months>. <how it keeps>." The storage months are the state from_storage.
    When the areas have different harvest months the note gives their union "depending on the area", so it never
    contradicts the calendar of one area; no keeping time shorter than the storage months shown in the calendar."""
    if iid in COLD:
        t_it, t_en = COLD[iid][:2]
        it = f"Si conserva in cella frigorifera{' ' + t_it if t_it else ''}."
        en = f"It keeps in cold storage{' ' + t_en if t_en else ''}."
    elif iid in KEEPING:
        it, en = KEEPING[iid]
    else:
        it, en = "Si conserva in cantina, in fruttaio o come prodotto secco.", "It keeps in a cellar, fruit store or dried."
    if hv:
        by_area = " secondo l'area" if varies else ""
        it, en = f"{harvest_phrase(hv, 'it')}{by_area}. {it}", f"{harvest_phrase(hv, 'en')}{' depending on the area' if varies else ''}. {en}"
    if iid in FRESH:
        it, en = f"{FRESH[iid][0]} {it}", f"{FRESH[iid][1]} {en}"
    if iid in PEAK_NOTE:
        it, en = f"{it} {PEAK_NOTE[iid][0]}", f"{en} {PEAK_NOTE[iid][1]}"
    return it, en


def main():
    db = load_json(DATA / "database.json")
    stats = {"italy": 0}
    for it in db["items"]:
        iid, s = it["id"], it["seasonality"]
        parts_it, parts_en = [], []
        if iid in STORAGE and (s.get("italy_national") or s.get("italy_macro_areas")):
            cal = it.get("agricultural_calendar_italy") or {}
            per_area = [frozenset((cal.get(a) or {}).get("harvest_months") or []) for a in AREAS]
            per_area = [h for h in per_area if h]
            hv = sorted(set().union(*per_area)) if per_area else []
            a, b = italy_note(iid, hv, len(set(per_area)) > 1)   # areas differ: the months are the union of the areas
            parts_it.append(a)
            parts_en.append(b)
            stats["italy"] += 1
        if parts_it:
            s["availability_note"] = {"it": " ".join(parts_it), "en": " ".join(parts_en)}
        else:
            s.pop("availability_note", None)
    save_json(DATA / "database.json", db)
    print(stats)


if __name__ == "__main__":
    main()
