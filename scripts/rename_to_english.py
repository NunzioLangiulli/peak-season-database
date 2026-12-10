"""Italian folder and file names -> English (user request, 2026-12-08, before database 1.3.0). Idempotent.

- Moves the local folders: fonti_locali/ -> local_sources/ (loghi_fonti/ -> source_logos/, originali/ -> originals/),
  schemi_interfaccia/ -> ui_previews/ (anteprime_fase2/ -> phase2/), data/raw/porzioni/ -> data/raw/portions/.
- Renames the UI preview PNGs with the English names also used by preview_screens.py (number prefix kept).
- Rewrites the paths stored in data/database.json and data/merged_items_archive.json (through common.load_json /
  save_json). Third-party file names (source PDFs as published) are not renamed.
Usage:  python scripts/rename_to_english.py [--dry-run]
"""
import sys
from pathlib import Path

from common import DATA, load_json, save_json

ROOT = Path(__file__).resolve().parent.parent
FOLDERS = [  # (old, new), parents first
    ("fonti_locali", "local_sources"),
    ("local_sources/loghi_fonti", "local_sources/source_logos"),
    ("local_sources/source_logos/originali", "local_sources/source_logos/originals"),
    ("schemi_interfaccia", "ui_previews"),
    ("ui_previews/anteprime_fase2", "ui_previews/phase2"),
    ("data/raw/porzioni", "data/raw/portions"),
]
# paths written in the data files (longest first)
PATHS = [("fonti_locali/loghi_fonti/originali/", "local_sources/source_logos/originals/"),
         ("fonti_locali/loghi_fonti/", "local_sources/source_logos/"),
         ("fonti_locali/", "local_sources/"),
         ("data/raw/porzioni/", "data/raw/portions/"),
         ("schemi_interfaccia/anteprime_fase2/", "ui_previews/phase2/"),
         ("schemi_interfaccia/", "ui_previews/")]
PREVIEWS = {  # preview screen names (scripts/preview_screens.py and existing PNGs)
    "01_home_griglia": "01_home_grid", "02_home_lista_climaterico": "02_home_list_climacteric",
    "03_home_calendario": "03_home_calendar", "04_legenda": "04_legend", "05_aiuto_climaterico": "05_help_climacteric",
    "06_modalita_spesa_attiva": "06_shopping_mode_on", "08_home_calendario_dark": "08_home_calendar_dark",
    "10_scheda_pomodoro_completa": "10_detail_tomato_full", "11_scheda_mela_completa": "11_detail_apple_full",
    "12_scheda_cece_stima": "12_detail_chickpea_estimate", "13_scheda_dato_mancante": "13_detail_missing_data",
    "14_scheda_aglio_dark": "14_detail_garlic_dark", "15_lista_spesa": "15_shopping_list",
    "16_come_conservarli": "16_how_to_store", "17_impostazioni_complete": "17_settings_full",
    "18_sezioni_scheda": "18_detail_sections", "19_scheda_sezioni_personalizzate": "19_detail_custom_sections",
    "20_notifica_blocco_lista_evidenziata": "20_notification_lock_list_highlighted",
    "21_notifica_solo_lista": "21_notification_list_only", "22_notifica_senza_lista": "22_notification_no_list",
    "23_notifiche_dopo_spesa_e_picco": "23_notifications_after_shopping_and_peak",
    "30_senza_dati_sezione_chiusa": "30_no_data_section_closed", "31_filtro_includi_senza_dati": "31_filter_include_no_data",
    "32_scheda_riferimento_mediterranea": "32_detail_reference_mediterranean",
    "33_scheda_riferimento_italia": "33_detail_reference_italy", "34_famiglia_solanaceae": "34_family_solanaceae",
    "35_mesi_gennaio_centrato": "35_months_january_centred", "36_mesi_dicembre_centrato_dark": "36_months_december_centred_dark",
    "37_zone_climatiche_mappa": "37_climate_zones_map", "38_zone_climatiche_mappa_dark": "38_climate_zones_map_dark",
    "39_galleria_schermo_intero": "39_gallery_full_screen", "40_filtri_avanzati_dark": "40_advanced_filters_dark",
    "41_lista_spesa_vuota": "41_shopping_list_empty", "42_impostazioni_personalizzata_dark": "42_settings_custom_dark",
    "43_scheda_carciofo_atlantica": "43_detail_artichoke_atlantic", "44_aiuto_deperibilita": "44_help_perishability",
    "44_etichetta_zona_atlantica": "44_label_zone_atlantic", "45_aiuto_link_utili": "45_help_useful_links",
    "45_come_conservarli_inizio": "45_how_to_store_top", "46_scheda_orzo_carboidrati": "46_detail_barley_carbohydrates",
    "46_valori_sostenibilita": "46_sustainability_values", "47_aiuto_carboidrati": "47_help_carbohydrates",
    "47_conservazione_etilene": "47_storage_ethylene", "48_icona_verdura": "48_icon_vegetables",
    "49_scheda_scorzonera_inulina": "49_detail_black_salsify_inulin", "50_scheda_gombo_differenza": "50_detail_okra_difference",
    "51_aiuto_inulina": "51_help_inulin", "52_proposte_icona_allergeni": "52_icon_proposals_allergens",
    "53_scheda_grano_allergeni": "53_detail_wheat_allergens", "54_scheda_fava_favismo": "54_detail_broad_bean_favism",
    "55_proposte_icona_composti_bioattivi": "55_icon_proposals_bioactive_compounds",
    "56_icona_composti_bioattivi_C1": "56_icon_bioactive_compounds_C1",
    "57_composti_bioattivi_e_allergeni_grano": "57_bioactive_compounds_and_allergens_wheat",
    "58_anteprima_bioattivi_allergeni": "58_preview_bioactives_allergens",
    "59_lista_calcolatore_altri_articoli": "59_list_calculator_other_items", "60_lista_calcolatore_en": "60_list_calculator_en",
    "61_calcolatore_it_en": "61_calculator_it_en", "62_calcolatore_callout_it_en": "62_calculator_callout_it_en",
    "63_scheda_mela_parte_edibile": "63_detail_apple_edible_portion", "64_calcolatore_spaziato": "64_calculator_spaced",
    "65_calcolatore_box_centrati": "65_calculator_boxes_centred", "66_calcolatore_stesso_spazio": "66_calculator_same_spacing",
    "70_tour_primo_avvio": "70_tour_first_launch", **{f"7{i}_tour_pagina_{i}": f"7{i}_tour_page_{i}" for i in range(2, 8)},
    "78_tour_benvenuto_dark": "78_tour_welcome_dark", "80_zona_climatica_primo_avvio": "80_climate_zone_first_launch",
    "81_zona_climatica_primo_avvio_dark": "81_climate_zone_first_launch_dark",
    "82_scheda_cosa_si_mangia": "82_detail_what_you_eat", "83_scheda_cosa_si_mangia_dark": "83_detail_what_you_eat_dark",
    "84_cosa_si_mangia_dettaglio": "84_what_you_eat_close_up", "84_cosa_si_mangia_dark_dettaglio": "84_what_you_eat_dark_close_up",
    "85_icone_coltello_posate": "85_icons_knife_cutlery", "86_icone_coltello_posate_grandi": "86_icons_knife_cutlery_large",
}
OTHER_FILES = {"ui_previews/proposte_icone_2026-11-12.png": "ui_previews/icon_proposals_2026-11-12.png"}


def fix(o):
    if isinstance(o, dict):
        return {k: fix(v) for k, v in o.items()}
    if isinstance(o, list):
        return [fix(x) for x in o]
    if isinstance(o, str):
        for a, b in PATHS:
            o = o.replace(a, b)
    return o


def main():
    dry = "--dry-run" in sys.argv
    for old, new in FOLDERS:
        src, dst = ROOT / old, ROOT / new
        if src.exists():
            if dst.exists():
                sys.exit(f"both {old} and {new} exist: merge them by hand")
            print(f"move {old} -> {new}")
            if not dry:
                src.rename(dst)
    pv = ROOT / "ui_previews" / "phase2" / "v2"
    for f in sorted(pv.glob("*.png")) if pv.exists() else []:
        if f.stem in PREVIEWS:
            print(f"rename {f.name} -> {PREVIEWS[f.stem]}.png")
            if not dry:
                f.rename(f.with_name(PREVIEWS[f.stem] + ".png"))
    for old, new in OTHER_FILES.items():
        if (ROOT / old).exists():
            print(f"rename {old} -> {new}")
            if not dry:
                (ROOT / old).rename(ROOT / new)
    for p in (DATA / "database.json", DATA / "merged_items_archive.json"):
        d = load_json(p)
        n = sum(p_[0] in s for s in [p.read_text(encoding="utf-8")] for p_ in PATHS)
        new = fix(d)
        if new != d:
            print(f"{p.name}: paths rewritten")
            if not dry:
                save_json(p, new)
        elif n == 0:
            print(f"{p.name}: no old paths")


if __name__ == "__main__":
    main()
