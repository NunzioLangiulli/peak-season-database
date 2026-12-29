# Phase 1 scripts – execution order

Every script reads and rewrites `data/database.json` (unless stated otherwise) and is described in its own docstring.
Hand-curated configurations, with source quotes, are in `scripts/config/`; downloaded raw data in `data/raw/` (not published).

Note: `build_index.py`, `migrate_draft.py` and `fix_corn_sweet.py` read the original draft (`data/_backup_bozza_2026-11-04/`), which is not published: they document how the database was started and cannot be re-run from this repository.

## 1. Sources, index and migration
1. `fetch_sources.py` – downloads/caches the web sources
2. `build_index.py` – `data/items_index.json` (master list, codes and URLs per source)
3. `migrate_draft.py` – moves the draft into the final structure

## 2. Nutrition
4. `enrich_nutrition.py` – CREA + BDA-IEO, %NRV, EU claims
5. `enrich_fdc.py` – USDA FDC for products without CREA/BDA
6. `fill_micros_fdc.py` – FDC vitamins/minerals where CREA/BDA do not report them
7. `fix_corn_sweet.py` – maize = fresh corn on the cob (BDA-IEO 50086)
8. `enrich_protein.py` – LARN reference for protein

## 3. Seasonality, calendar, botany
9. `extract_local_pdfs.py`, `enrich_seasonality.py` – local PDFs, EUFIC, vote across sources; `enrich_special_seasonality.py` – products missing from the calendars (nectarine, truffles per Law 752/1985, Caesar's mushroom); `estimate_zone_gaps.py` – estimates for zones without data (`seasonality.estimates`, shown with ≈ and switchable off; exotic produce: "Not grown here"); `apply_curated_seasonality.py` – Italian seasonality from specific sources read by hand for the products added on 2026-11-05 (`config/italy_seasonality_curated.json`: Orto da Coltivare, Slow Food, Province of Cuneo, product specifications); `apply_seasonality_curve.py` – full early → peak → end-of-season curve for the Italian macro-areas (case 1: perishable summer produce aligned with open-field harvest; case 2: short gaps closed; case 3: stored produce with `seasonality.availability_note`; rule in `metadata.seasonality_curve_method`, provenance in `seasonality.curve_basis`), to run after `apply_curated_seasonality.py` and before `estimate_zone_gaps.py`; `audit_seasonality_curves.py` – check of peaks, flat curves, gaps and harvest/season differences (`data/seasonality_audit.json`); `enrich_zone_gaps.py` – missing EUFIC zones (Austrian calendar, Mediterranean derived from Southern Italy); `enrich_zone_gaps_national.py` – EUFIC zones still empty, filled from national calendars (2026-12-10, `config/national_calendars_curated.json`: Verbraucherzentrale for the Continental zone, open-field months only; Interfel for the Atlantic zone), only the listed cells, never over EUFIC data; run before `estimate_zone_gaps.py`
10. `enrich_botany.py`, `verify_botany.py` – EPPO, WFO, GBIF
11. `build_cultivation_notes.py` – growing notes from Orto da Coltivare
11a. `apply_curated_calendar.py` – growing calendar of products outside the ODC tables, read by hand from the ODC sheets (`config/agricultural_calendar_curated.json`)

## 4. Varieties and territories
12. `fetch_eambrosia.py`, `verify_dop_igp.py` – PDO/PGI on the EU register; `fetch_gi_specifications.py` – texts of the specifications (register API and Official Journal) and their harvest sentences, saved in `data/raw/gi_specifications/` (local)
13. `fetch_text_pages.py`, `fetch_slowfood.py`, `verify_varieties.py` – variety checks on text sources
14. `verify_varieties_eu.py` – second check on the EU Common Catalogue; `curate_varieties.py` – curated additions and fixes (flat peach, wrong Slow Food links)
15. `apply_upov.py` – UPOV species code + varieties registered in Italy
16. `verify_plant_part.py` – plant part used
17. `enrich_pat.py` – Traditional Agri-food Products (MASAF)

## 5. Storage and postharvest
18. `enrich_postharvest.py` – UC Davis / HB66
19. `enrich_foodkeeper.py`, `apply_foodkeeper_modes.py` – FoodKeeper home storage times
20. `enrich_chilling.py` – HB66 Tab. 1-2 (chilling injury, freezing)
21. `apply_hb66_curated.py` – values from HB66 chapters (`config/hb66_chapter_curated.json`); `apply_ethylene_curated.py` – ethylene classes at 20 °C of the ripe fruit from HB66 chapters (`config/ethylene_curated.json`), recomputes keep_away_from; must also be re-run after `apply_texts.py`, which regenerates the notes
22. `apply_kader_class.py` – Kader respiration class + perishability
23. `mark_not_applicable.py` – non-applicable fields (dried products, exotic produce)
24. `apply_home_storage.py` – where to store it at home (UC Davis + FoodKeeper)
25. `mark_structural_na.py` – other fields empty by definition
26. `fix_audit.py` – fixes from the re-check
27. `apply_compat_groups.py` – compatible storage groups (HB66 Tab. 1)
27a. `apply_pending_verification.py` – resolves the draft values still pending verification (2026-12-07, `config/pending_verification_curated.json`): growing calendar of fruit, herbs and cereals from Orto da Coltivare sheets, the Sicilian and Emilia-Romagna integrated production specifications and PDO/PGI specifications (harvest only, representative territory); Italian seasonality of oregano, porcini and oyster mushroom; single postharvest, home storage and botany values (HB66, Altroconsumo, ER specifications, WFO). Every value keeps the source quote in `data_completeness.notes`. Draft values without a source go to `data/draft_legacy_values.json` and become null; the moon phase is never stored (traditional practice with no scientific basis, `not_applicable` for every product); mushroom growing calendar and fruit-tree sowing depth are `not_applicable`. Rules in `metadata.agricultural_calendar_rules`. Re-run `estimate_zone_gaps.py`, `build_source_registry.py` and the final steps afterwards
27b. `apply_storage_availability_notes.py` – rewrites `seasonality.availability_note` for long-keeping produce from the final growing calendar (2026-12-10): harvest months from `agricultural_calendar_italy`, cold-store wording for apple, pear, kiwi and quince (temperature and keeping time from their HB66 storage text), and for produce stored in the EUFIC data a sentence on the European zones (end-of-season months after harvest = local produce from storage). Run after `apply_pending_verification.py`
27c. `apply_storage_state.py [--write]` – seasonality state `from_storage` (Da Conservazione / From Storage, user decision 2026-12-10): in Italy, for long-keeping produce, the months after the harvest that are available only from storage (rule curves are first recomputed with the final harvest months; voted peaks are kept); in the EU zones, EUFIC months where stored >= fresh (fresh < 0.5), smoothed so that no isolated storage month is left; then re-runs `estimate_zone_gaps.py`. Without `--write` it only prints the changes. With `--write` it also writes the `from_storage` and `end_of_season` ("Fine Stagione (Ultime raccolte)") entries of `metadata.seasonality_states_legend`. Harvest months of estimated Italian curves (2026-12-10): produce eaten dried (cereals, dried pulses, nuts, carob) has no peak and its harvest months are in season; for other storage produce the last month of a harvest of at least 3 months is end of season.
27d. `apply_review_fixes.py [--write]` – corrections of the full review of 2026-12-29 (`config/review_fixes.json`, `data/database_review.md`): vitamin A in retinol equivalents and missing BDA-IEO values, unsourced edible portions, garden calendar of 4 products, Italian curves realigned to the verified harvest months, compatibility lists, texts, links, photo licence. Idempotent; without `--write` it only prints the changes. Values replaced later by 27e are left alone
27e. `apply_expansions.py [--write | --check-quotes]` – expansions approved on 2026-12-29 (`config/expansions_2026_12.json`, `config/cam_calendar_2020.json`): harvest evidence with verbatim quotes, harvest months and Italian season of products without one, lychee and lime not applicable, dried produce from storage outside the harvest, EUFIC "mangold" for Swiss chard, beta-carotene among the compounds, ministerial calendar as a check, LARN 2024 citation. Idempotent; without `--write` it only prints the changes; `--check-quotes` looks for every quote in the saved documents. Then `apply_storage_availability_notes.py`, `enrich_zone_gaps_national.py`, `estimate_zone_gaps.py` and the steps from 35 on

## 6. Compounds, allergens, portions, sustainability
28. `enrich_bioactives.py`, `enrich_polyphenols.py` – USDA carotenoids, USDA flavonoids, Phenol-Explorer
29. `enrich_allergens_portions.py` – allergens per Reg. (EU) 1169/2011, LARN portions
30. `enrich_footprint.py` – carbon and water footprint (SU-EATABLE LIFE; AGRIBALYSE 3.1 for culinary herbs)
30a. `enrich_edible_parts.py [--dry-run]` – what is eaten and what is usually discarded (`nutrition_and_sustainability.edible_parts`, 2026-12-07): "discarded" from USDA SR28 `FOOD_DES.Ref_desc` (raw file `data/raw/usda_sr28/sr28asc.zip`), "edible" from the introduction of the USDA HB66 chapter; exact matches only, English text and Italian translation curated in `config/edible_parts_curated.json` with the source quote (checked against the source on every run). Writes {it, en} directly (no `localize_fields.py` needed); re-run `build_source_registry.py` and steps 38-38c afterwards. Does not touch `edible_portion_percentage`
31. `set_sustainability_summary.py` – EUFIC summary in the metadata

## 7. Texts, images, sources
32. `sync_nutrient_mentions.py --apply` – aligns "rich in / source of" with the claims (edits `scripts/texts/`)
33. `apply_texts.py` – IT/EN texts from `scripts/texts/block_*.json`; `merge_items.py` – merged products (leaf beet into chard); `add_items.py` – products added as exceptions (white truffle); the 44 products added on 2026-11-05 are in the catalogue (`added`) with their mappings in `config/new_items_2026_11_05.json` (HB66 chapter, USDA FDC entry and code) and `fix_new_items.py` (commercial storage times, nutrition not available)
34. `download_images.py`, `sync_images.py --renumber --prune`, `make_image_review.py`; review by view type: `apply_image_types.py` (classification in `config/image_view_types.json`), `find_image_candidates.py`, `make_candidates_review.py`, `apply_image_selection.py`
33a. `build_production_italy.py` – where each product is grown in Italy (2026-12-10): ISTAT regional crop statistics 2025 (`data/raw/istat_coltivazioni/`, mapping in `config/production_italy_curated.json`) → `item.production_italy` (total tonnes, share by macro-area and region, top 3 regions) and `metadata.italy_regions_legend`; adds a cross-check note from the JRC AGRI4CAST regional statistics for durum wheat and barley
33b. `build_field_phenology.py` – growth stages observed in the field (2026-12-10): EFSA/WUR curated phenology data (Zenodo 17658924, `data/raw/efsa_bbch_zenodo/`), config `config/field_phenology_curated.json`; months of sowing, emergence, flowering, ripeness and harvest by Italian macro-area (GISCO NUTS 2) and EUFIC zone (EEA biogeographical regions, LAEA projection) → `item.field_phenology` (winter and spring barley, potato)
34a. `verify_eu_reference_calendars.py` – cross-check only (2026-12-10, `config/eu_reference_calendars_curated.json`): European Commission fruit and vegetables calendar (produce harvested by season in three climate zones) against the EUFIC zone months, and USDA FAS EU crop calendar against the Italian growing calendar of durum wheat and barley; writes notes in `data_completeness.notes` and the zone descriptions in `metadata.eufic_climatic_zones_legend.<zone>.eu_commission_description`; changes no data value, except empty calendar cells and EUFIC zones without data (filled from the Commission calendar with the typical months of the season, user rule of 2026-12-10, `metadata.seasonality_source_rules`), and except empty calendar cells filled from the EFSA/WUR field observations (`efsa_observations` in the config: winter barley); also checks rice and wheat against the JRC AGRI4CAST crop calendars
35. `build_source_registry.py` – sources used and useful links per product
36. `tidy_notes.py` – note clean-up
37. `localize_fields.py` – **last transformation step**: makes the descriptive fields written in Italian by the previous scripts bilingual {it, en} (basis, derivation, method, note). Scripts in steps 21-36 write Italian strings: if one of them is re-run, re-run this one and the following ones too
37a. `polish_source_notes.py` – rewrites the storage source notes (`estimated_shelf_life_days.basis`) and the seasonality notes (`derivation_notes`) in plain language, with no field names, Italian translations of the FoodKeeper notes and "if the sources disagree, the value most sources agree on is used" (2026-11-20). It only changes the old wording, so it is safe to re-run
38. `build_help.py` – IT/EN vocabulary of coded values, glossary (`config/glossary.json`), `field_help` and `help_refs` for the "?" icons
39. `build_source_catalog.py` – description, authority, contents and uses of every source (`config/source_descriptions.json`) and cases of conflict between sources (`config/source_conflicts.json`)

38a. `build_app_support_metadata.py` – database release (`metadata.version` = GitHub release tag, semantic versioning: patch = text/data fixes, minor = new fields or content, major = breaking format changes; set in `DB_VERSION` / `DB_RELEASE_DATE`) and information and rules used by the app, written into the database ("database first, app second"): IT/EN botanical family names, ISO codes and zone colours, order and rules of the reference calendar, short_name/site_url/favicon of the sources, state and category icons, ethylene rules
38b. `ux_terminology.py` – in user-facing texts "alimento/alimenti" and "food/foods" become "prodotto/prodotti" and "product/produce" (source proper names and "alimenti di origine animale" are kept); run before `title_case_labels.py`
38e. `merge_slow_down_into_storage.py` – for non-climacteric produce, adds to storage_instructions only the slow_down information it was missing (2026-11-13); the app no longer shows slow_down for them
38f. `clean_garden_notes.py` – removes area garden notes that only repeat the sowing/harvest chart and the "Calendario ricavato…" source note; keeps notes with extra information (2026-11-13)
38d. `apply_storage_display_review.py` – "Where to Store It" (2026-11-13): "At Room Temperature" label; advice without "once cut" for the fridge and for products with no location, and without sentences repeating storage_instructions (rules in `apply_home_storage.py`)
38c. `title_case_labels.py` – **last step**: short labels in Title Case ("In Frigorifero", "Non Climaterico"), in IT and EN; not sentences nor registered official names. Re-run after `build_help.py` and `build_source_catalog.py`, which regenerate vocabulary and glossary

**Shared description corpus** (`corpus.py`, automatic): `common.load_json` expands the `{corpus_ref, specific_addition}` references of `data/database.json` into full text, and `common.save_json` compacts them again into `shared_descriptions_corpus` (descriptive texts repeated in at least 2 products, with readable keys kept between saves). Scripts therefore always work on full texts; to read the file as stored: `load_json(path, raw=True)`.

**Peak Season Admin Studio** (`admin_studio/` folder of the app repository, started with `app/admin_studio/Start_Admin_Studio.bat` / `.sh`, instructions in its `README.md`): browser dashboard for texts (`data/ui_copy.json`, shared corpus, product descriptions), images (main photo, view type, download from Wikimedia/USDA ARS with licence), icons (`data/ui_config.json`, read by `build_app_support_metadata.py` for database entries), source logos (publisher, title, uploaded logo), general and per-product links (`config/link_overrides.json`, applied by `apply_link_overrides.py` and by `build_source_registry.py`) and build (asset sync, Android APK). Every save validates the database and restores the files if validation fails. `copy_editor.py` is kept only for compatibility and starts the Studio. `sync_images.py` respects hand-picked main photos (`assets/images/_primary_manual.json`).

Very last step, after `build_nutrition_claims_rules.py`: `capitalize_display_texts.py` – every text shown by the app starts with a capital letter, compound names (`main_compounds`) are in Title Case, lower-case proper nouns found in product texts are capitalised (rules and exceptions in `display_case.py`; `validate_db.py` reports any text that breaks the rule) (2026-11-20). `title_case_labels.py` also capitalises each part of "Sodio/Sale".

After `title_case_labels.py`: `build_nutrition_claims_rules.py` – `metadata.nutrition_claims_eu_rules` (group, nutrient and tone of every claim, keyed by the exact IT text) and a stable `key` for vitamins and minerals. `build_app_support_metadata.py` also writes `metadata.detail_display_rules`, perishability colours (`perishability_legend.levels[].color_hex`), footprint levels and colours (`environmental_footprint_method.levels`) and source publisher/title/logo (`config/source_display.json`, also in the glossary sources).

## 8. Checks and reports
40. `validate_db.py` – JSON Schema
41. `audit_db.py` – item-by-item re-check, glossary, vocabulary and sources (`data/audit_findings.json`)
41a. `review_db.py [block …]` – independent, read-only review: recomputes every block from the raw sources without using the enrichment scripts (`data/raw/review_findings.json`, local). Blocks can run in parallel
41b. `check_links.py [--all] [--host …]` – status of every URL in the database (`data/raw/link_check.json`, local); the results of the last full review are in `data/database_review.md`
42. `template_coverage.py` – coverage of the original template (`data/template_coverage.json`)
43. `make_report.py` – `data/scraping_report.md`; `make_db_guide.py` – `data/database_guide.md`; `make_excluded_report.py` – `data/excluded_candidates_report.md` (products excluded by the inclusion rule)

One-off maintenance (2026-12-08, already run, not part of the pipeline): `rename_to_english.py` renames the Italian folders and files (`local_sources/`, `ui_previews/`, `data/raw/portions/`, preview PNGs) and rewrites the paths in `database.json` and `merged_items_archive.json`; `translate_internal_notes.py [--dry-run]` translates the internal notes (`_doc*`, source access and licence notes, catalogue reasons) into English, leaving in Italian the texts that feed `data_completeness.notes` or Italian user texts.

## 9. Phase 2 – Flutter app (`app/`, separate repository next to this one)
44. `build_app_assets.py [--force]` – **after every change to the database or images**: copies `data/database.json` minified and without `data_completeness` (with the shared corpus: the app resolves `corpus_ref`) and `data/ui_copy.json` into `app/assets/data/`, converts images to WebP (`app/assets/images/thumb/` 600 px for cards, `full/` 1080 px for the gallery)
45. `preview_screens.py [screen_name ...]` – PNG previews of the screens (web build + Playwright/Edge) in `ui_previews/phase2/`; instructions in the docstring
46. `fetch_source_favicons.py` – favicons of the source websites (largest icon declared by the site, then the organisation's site, then Google's favicon service) in `app/assets/sources/<key>.png`; originals in `data/raw/favicons/`
