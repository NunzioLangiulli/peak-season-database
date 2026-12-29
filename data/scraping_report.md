# Peak Season – Phase 1 report: building, organising and validating the database

Generated on 2026-12-29 by `scripts/make_report.py` · database v1.4.0 · 152 products · schema `data/schema.json` (JSON Schema 2020-12).

This report explains the method used to build the database, how it is organised (records, metadata, sources, glossary, bilingualism) and how it was checked. The field-by-field guide is in `data/database_guide.md`.

## 1. Summary

| Item | Value | Notes |
|---|---|---|
| Products | 152 | Vegetables 71, Fruit 55, Herbs and spices 10, Mushrooms 10, Cereals 6 |
| Catalogued sources | 66 | each with description, authority, contents and uses (§4) |
| Sources used per product | average 23.8 | `sources_by_topic.sources_used` |
| Documented source conflicts | 19 | with decision and rationale (§5) |
| Glossary entries ("?" icons) | 44 | 42 linked fields, 651 references in products |
| Bilingual {it, en} texts | 7435 | everything the user reads exists in Italian and English (§3.4) |
| Schema validation | 0 data errors | only image-file warnings remain (0) |
| Systematic re-check (data) | 1 errors, 9 to review, 19 informational | all explained (§6.3) |
| Values still to verify | 0 | draft values verified on 2026-12-07 or retired to draft_legacy_values.json (§7) |
| Fields without data | 2660 | real gaps, mapped in §7 |
| Non-applicable fields, with reason | 2436 | e.g. chilling injury for produce that is not sensitive |

## 2. How it was built

### 2.1 Principles

- **No invented data.** Every value comes from a catalogued source, given in the `source` field or in the `sources_by_topic` block; where no source exists the field stays empty (null) and is listed in `data_completeness.missing_fields`.
- **Official and scientific sources first**, with a declared priority order per topic (e.g. nutrition: CREA → BDA-IEO → USDA FoodData Central).
- **Per-value traceability**: for nutrients the source is given value by value; for postharvest data the HB66 chapter or table; for footprints the number of studies and the range.
- **Declared approximations**: if a source lacks the exact entry the closest one is used and flagged as approximate; estimates (e.g. respiration class from Q10) are flagged as estimated and explained in the `basis` field.
- **Not applicable ≠ missing**: a field that by definition does not apply (e.g. chilling injury for produce that does not suffer from it) is marked N/A with a reason and not counted as a gap.
- **The initial draft as a starting point, not as a source**: its 91 products were migrated into the structure; every value differing from the sources is recorded as a discrepancy, every unverifiable value is removed from the app and preserved in `data/draft_legacy_values.json` (1344 values).

### 2.2 Pipeline

The database is produced by Python scripts run in a fixed order (`scripts/README.md`). Every script has a docstring with source, method and usage.

| Phase | What it does |
|---|---|
| 1. Sources and index | downloads and caches the sources (`data/raw/`), builds the master list with each source's codes, migrates the draft |
| 2. Nutrition | CREA and BDA-IEO, USDA for missing items, recomputed %NRV and EU claims, LARN reference for protein |
| 3. Seasonality and botany | vote across Italian calendars, EUFIC map and EUFIC national sources; EPPO, WFO, GBIF; growing notes |
| 4. Varieties and territories | variety checks on texts, Slow Food and the EU Common Catalogue; PDO/PGI on eAmbrosia; UPOV codes; MASAF PAT |
| 5. Storage | USDA HB66 (tables and chapters), Kader classes, FoodKeeper and UC Davis home guide, compatibility groups |
| 6. Compounds, allergens, sustainability | USDA carotenoids and flavonoids, Phenol-Explorer, Reg. (EU) 1169/2011, LARN portions, SU-EATABLE LIFE, AGRIBALYSE |
| 7. Texts, images, sources | IT/EN texts realigned with the data, licensed images, per-product source register |
| 8. Bilingualism and help | `localize_fields.py` (last transformation step), `build_help.py` (vocabulary, glossary), `build_source_catalog.py` (source catalogue and conflicts) |
| 9. Checks and reports | JSON Schema validation, item-by-item re-check, template coverage, reports |

Choices that require judgement (quotes from HB66 chapters, mappings between entries of different sources, source descriptions, glossary, conflicts) live in hand-curated configuration files in `scripts/config/`, each with the quote or page of the source: every decision can be read and changed without touching the code.

## 3. How it is organised

`data/database.json` has two parts: `metadata` (everything that applies to the whole database) and `items` (one record per product).

### 3.1 A product record

| Block | Content |
|---|---|
| `id, names, category` | identity: stable id, IT/EN names (common, alternative), category |
| `botany` | scientific name, family, genus, EPPO/GBIF/UPOV codes, plant part used |
| `italian_varieties_and_territories` | verified varieties (EU Common Catalogue, Slow Food, texts), PDO/PGI (eAmbrosia), PAT (MASAF), varieties registered in Italy |
| `images` | gallery with author, licence and source URL for every photo |
| `seasonality` | month-by-month state for 3 Italian macro-areas and 6 European climate zones, with zone-by-zone provenance |
| `agricultural_calendar_italy` | sowing, transplanting, harvest by macro-area; growing parameters |
| `buying_guide` | how to choose it, signs of quality and spoilage |
| `ripening_and_storage` | climacteric/non-climacteric, ethylene, respiration and perishability, chilling injury, commercial and home storage, compatibility |
| `nutrition_and_sustainability` | values per 100 g with a source per value, %NRV, EU claims, bioactive compounds, allergens, LARN portions, carbon and water footprint |
| `sources_by_topic` | sources used by topic and useful links |
| `data_completeness` | missing fields, fields to verify, non-applicable fields, discrepancies with the draft, notes |
| `help_refs` | glossary entries relevant to that product ("?" icons) |

### 3.2 Metadata

| Field | Content |
|---|---|
| `official_sources` | source catalogue: what it is, why it is authoritative, what it offers, for which topics and products it was consulted |
| `source_conflicts` | general cases of disagreement between sources: why, what was decided and why |
| `glossary` | short but complete explanations of concepts, with sources, for the "?" icons |
| `vocabulary` | IT/EN labels of every coded value (e.g. `climaterico` → "Climaterico" / "Climacteric"), with the glossary link |
| `field_help` | which glossary entry explains each field |
| legends and methods | seasonal states, EUFIC zones, macro-areas, seasonality method, postharvest, perishability, storage, footprints |
| `sustainable_diet_summary` | EUFIC summary on sustainable diets |

### 3.3 The help system ("?" icons)

An explanation is written once, in the glossary, and reached from several places:

- **from the field**: `metadata.field_help` links 42 field paths (e.g. `ripening_and_storage.ripening_type`) to the entries that explain them;
- **from the value**: every value of `metadata.vocabulary` (25 groups) can point to an entry (e.g. `climaterico` → entry *climacteric*);
- **from the product**: `item.help_refs` lists the entries relevant to that product and the fields where they are shown, computed from the content (allergens, gluten, PDO, PAT, favism for broad beans, Q10 estimates, greenhouse growing…);
- **from one entry to another**: `see_also`; and **from the source**: `official_sources[].used_for.glossary_entries`.

Every entry has `term`, `short` (one line for the tooltip) and `text` (full explanation) in IT and EN, and its sources with name and URL resolved from the catalogue. The app therefore holds no help texts of its own: it reads everything from the database.

Entries: *Climacteric Produce*, *Non-climacteric Produce*, *Ethylene*, *Keep It Away from*, *Perishability*, *Chilling Injury*, *Lowest Safe Temperature*, *Freezing Point*, *Freezing Susceptibility*, *Optimal (Commercial) Conditions*, *Home Shelf Life*, *Where to Store It at Home*, *Produce to Store Together*, *Seasonality States*, *Italian Macro-areas*, *European Climate Zones*, *Estimate from Neighbouring Zone (≈)*, *Sowing, Transplanting and Harvest*, *Edible Portion*, *What You Eat*, *Available Carbohydrates*, *Inulin*, *Carbohydrates by Difference*, *NRV (Nutrient Reference Values)*, *EU Nutrition Claims*, *LARN (Italian Reference Intakes)*, *Reference Portion*, *Allergens (EU Reg. 1169/2011)*, *Gluten*, *Carotenoids*, *Polyphenols*, *Flavonoids*, *Carbon Footprint*, *Water Footprint*, *Heated Greenhouses and Seasonality*, *PDO and PGI*, *Traditional Agri-food Products (PAT)*, *Slow Food Presidia and Ark of Taste*, *Varieties*, *Scientific Name and Botanical Codes*, *Favism*, *Sources and Useful Links*, *Where It Is Grown*, *Field Growth Stages*.

### 3.4 Bilingualism

The app must work entirely in Italian or entirely in English. Conventions applied and checked by the audit:

- every user-facing text is an `{it, en}` object: names, texts, labels, advice, legends, glossary, source descriptions, rationales (`basis`, `derivation`, `method`, variety notes);
- coded values (category, seasonal state, classes, storage locations…) are stable keys translated through `metadata.vocabulary`, never shown as they are;
- nutrients and compounds keep `name`/`name_en` pairs;
- only proper names stay in their original language: varieties, PDO/PGI, PAT, scientific names, authors, licences, source names, verbatim quotes from sources;
- `data_completeness.notes` is an internal technical log in Italian, not used by the app.

## 4. Sources

The full catalogue, with description, authority, contents and the list of every product for which each source was consulted, sits at the top of the database (`metadata.official_sources`) and is reproduced in the guide. Summary:

| Source | Products | Used for |
|---|---|---|
| Regolamento (UE) n. 1169/2011 - Allegato XIII, Valori Nutritivi di Riferime | 152 | Allergens, %NRV |
| IEO SmartFood - Porzioni e frequenze (porzioni standard LARN-SINU) | 152 | Portions |
| EPPO Global Database | 150 | Botany |
| Regolamento (CE) n. 1924/2006 - indicazioni nutrizionali e sulla salute | 145 | EU Claims |
| LARN - SINU, V revisione 2024 (tabelle riassuntive, PDF locale) | 144 | LARN |
| Wikimedia Commons API | 143 | Images |
| World Flora Online - Plant List | 142 | Botany |
| USDA FoodData Central - SR Legacy (2018-04) | 135 | Bioactive Compounds, Nutrition, Texts |
| USDA ARS Agricultural Handbook 66 (2016) | 132 | Chilling Injury, Edible and Discarded Parts, Freezing_susceptibility, Plant_part |
| SU-EATABLE LIFE - database delle impronte di carbonio e idrica (Petersson e | 128 | Environmental Footprint |
| BDA-IEO - Banca Dati di Composizione degli Alimenti (Istituto Europeo di On | 120 | Nutrition, Texts |
| Pixabay API | 120 | Images |
| USDA FSIS FoodKeeper | 119 | Home Storage, Texts |
| MASAF - Elenco nazionale dei Prodotti Agroalimentari Tradizionali, XXVI rev | 117 | Texts, Traditional Products |
| EUFIC - Explore seasonal fruit and vegetables in Europe | 114 | European Seasonality, Texts |
| Orto da Coltivare (Matteo Cereda) - tabelle di semina PDF + schede | 110 | Growing Calendar, Plant_part_used, Seasonality, Texts, Varieties |
| My-PersonalTrainer | 109 | Plant_part_used, Varieties, Verification_texts |
| CREA Alimenti e Nutrizione - Tabelle di composizione degli alimenti (rev. 2 | 108 | Nutrition, Texts |
| UC Davis / Kader - Storing Fresh Fruits and Vegetables for Better Taste (UC | 106 | Home Storage |
| USDA National Nutrient Database for Standard Reference, Release 28 (SR28, 2 | 104 | Edible and Discarded Parts |
| USDA Database for the Flavonoid Content of Selected Foods, Release 3.3 (201 | 96 | Bioactive Compounds |
| ISTAT - Coltivazioni: superfici e produzione, dati regionali (dataflow 101_ | 94 | Where It Is Grown |
| Phenol-Explorer 3.6 - database del contenuto di polifenoli negli alimenti ( | 85 | Bioactive Compounds |
| Ministero dell'Ambiente - D.M. 10 marzo 2020 (CAM ristorazione collettiva), | 81 | Seasonality |
| UC Davis Postharvest Research and Extension Center - Produce Fact Sheets | 80 | Postharvest, Texts |
| EU Plant Variety Portal - Catalogo comune UE delle varieta' (agricole, orti | 75 | UPOV Code, Varieties |
| Bio Suisse - Calendario stagionale (Svizzera, PDF locale) | 70 | Seasonality, European Seasonality, Texts |
| Altroconsumo - Calendario frutta e verdura | 65 | Buying_guide, Home Storage, Plant_part_used, Seasonality, Texts, Varieties |
| WWF Italia - Il calendario della frutta e verdura di stagione (PDF locale) | 60 | Seasonality, Texts |
| Greenpeace Italia - Guida alla frutta e verdura di stagione (PDF locale) | 54 | Seasonality, Texts |
| Unsplash API | 53 | Images |
| eAmbrosia - registro UE delle indicazioni geografiche | 50 | PDO/PGI |
| Commissione europea, DG Agricoltura - Fruit and vegetables calendar (zone m | 50 | European Seasonality |
| Fondazione Slow Food per la Biodiversità - Presìdi e Arca del Gusto | 34 | Growing Calendar, Seasonality, Varieties |
| Regione Siciliana - Disciplinare di produzione integrata, Tecniche agronomi | 22 | Growing Calendar, Seasonality |
| Disciplinari di produzione DOP/IGP (registro UE eAmbrosia) - epoche di racc | 22 | Growing Calendar, Seasonality |
| MAPA (Spagna) - Calendario de siembra, recolección y comercialización, 2014 | 12 | European Seasonality |
| GBIF Backbone Taxonomy (funghi) | 10 | Botany |
| Verbraucherzentralen (Germania) - Saisonkalender Obst und Gemüse, 6a edizio | 8 | European Seasonality |
| AGRIBALYSE 3.1 (ADEME, Francia) - impatti ambientali degli alimenti | 7 | Environmental Footprint |
| Interfel (Francia) - Les fruits et légumes frais, calendario delle stagioni | 7 | European Seasonality |
| Provincia di Cuneo - Schede dei funghi commestibili | 5 | Plant_part_used, Seasonality |
| Regione Emilia-Romagna - Disciplinari di produzione integrata 2024, norme t | 4 | Growing Calendar, Plant_part_used |
| USDA Foreign Agricultural Service (IPAD) - Calendario colturale dell'Unione | 3 | Growing Calendar |
| Gesundheitsportal Österreichs - Saisonkalender (Ministero della salute aust | 2 | European Seasonality |
| Legge 16 dicembre 1985, n. 752 - Normativa quadro sui tartufi (art. 6, peri | 2 | Seasonality |
| EFSA/WUR - Curated crop phenology observations (BBCH), Zenodo 17658924, v20 | 2 | Growing Calendar |
| JRC AGRI4CAST - Crop calendars EU28 (riso; frumento invernale tenero e duro | 2 | Growing Calendar |
| JRC AGRI4CAST - Statistiche colturali regionali armonizzate EU27 (2025) | 2 | Where It Is Grown |
| iNaturalist (solo foto CC0 / CC BY / CC BY-SA) | 1 | Images |
| Istituto Superiore di Sanità - Rapporti ISTISAN 09/47 (carenza di G6PD e fa | 1 | Health Notes |
| Regione Emilia-Romagna, BUR 2012 - Disciplinare IGP Amarene Brusche di Mode | 1 | Growing Calendar, Seasonality |
| Biblioteca civica Bertoliana (Vicenza) - Scheda botanica del lampascione | 1 | Growing Calendar, Seasonality |
| NaturaSì - Frutta e verdura di stagione (schede prodotto) | 1 | Seasonality |
| USDA Foreign Agricultural Service - GAIN Report IT1730, Italian Rice Overvi | 1 | Growing Calendar |
| Rivista di Agraria (2007) - Il cardoncello | 1 | Seasonality |
| Servizi agricoli regionali (Veneto Agricoltura, ERSA FVG, ARSIAL) | 0 |  |
| EUFIC - European national sources on seasonal fruit and vegetables | whole database |  |
| EUFIC - Are seasonal fruit and vegetables better for the environment? | whole database |  |
| EEA - Biogeographical regions, Europe 2016 (Agenzia europea dell'ambiente) | whole database |  |
| FAO - Food energy: methods of analysis and conversion factors (Food and Nut | 0 |  |
| Regolamento (UE) n. 1169/2011 - Allegato XIV, Fattori di conversione per il | 0 |  |
| Asian Journal of Pharmaceutical and Clinical Research (2018) - Characteriza | 0 |  |
| Englyst, Quigley, Hudson (1994), The Analyst - Determination of dietary fib | 0 |  |
| USDA ARS - SR Legacy documentation (FoodData Central, 2018) | 0 |  |
| FAO Rice Conference (2004) - Ferrero e Nguyen, The sustainable development  | 0 |  |

Sources assessed but not used: ISMEA and regional calendars for fruit harvest periods (no structured data by macro-area); USDA ARS Image Gallery (few relevant images); MAPA calendar (Spain), cited by EUFIC but unreachable (404 pages). My-PersonalTrainer is used only for texts and links, never for numeric values.

## 5. Conflicts between sources and decisions

The cases are in `metadata.source_conflicts` (IT/EN). In short:

- **Many values in the initial draft did not match the official sources.** The draft had been compiled without specific references and mixed different sources and contexts. → *Decision:* The official source always prevails. The draft value is recorded as a discrepancy in the record and, if unverifiable, removed from the app but kept separately. *Why:* No invented data and no information lost.
- **CREA, BDA-IEO and USDA give different values for the same product.** Different samples, varieties, countries and methods (e.g. 'available' carbohydrates in Europe and 'by difference' in the USA). → *Decision:* Order of priority: CREA, then BDA-IEO (also to fill missing nutrients), USDA only when the first two are missing. The source is given for every value. *Why:* Italian tables describe the products sold in Italy.
- **Italian calendars do not always agree on in-season months.** They consider different areas, varieties and growing methods (open field, greenhouse). → *Decision:* For each month and macro-area the sources listing it are counted: with at least half of the votes the month is in season, with fewer it is early or end of season; the peak is the central months of a period of at least three months on which all sources agree. *Why:* Voting reduces the weight of any single source and the same rule applies to every product.
- **EUFIC gives data by country, not by climate zone, and does not list every product.** Each country has its own national source and countries span several zones. → *Decision:* Each country is assigned to its main zone; missing zones are filled with national sources listed by EUFIC or, for the Mediterranean zone, with Southern Italian seasonality. The origin is given zone by zone. *Why:* A declared approximation, useful for people using the app outside Italy.
- **Some produce (truffles, Caesar's mushroom, nectarine) are missing from Italian seasonal calendars.** Calendars cover cultivated produce and do not separate forms of the same species (peach and nectarine). → *Decision:* The most authoritative source available for that product is used: the harvest-period law for truffles, an institutional mushroom sheet for Caesar's mushroom, peach seasonality for nectarine. The source is stated in seasonality.italy_source or in the notes. *Why:* A declared, product-specific source is better than a gap.
- **For cucumber, eggplant, peppers and citrus FoodKeeper says fridge, the UC Davis guide room temperature.** FoodKeeper focuses on safety and shelf life, the UC Davis guide on taste: these products are chilling-sensitive and lose quality in the fridge. → *Decision:* The 'where' follows the UC Davis guide, durations follow FoodKeeper; the short label gives both options and the choice is explained in the record. *Why:* For a seasonality app keeping the flavour matters, without hiding the alternative.
- **HB66 storage life (weeks or months) is much longer than FoodKeeper's shelf life (days).** HB66 refers to commercial cold stores at optimal temperature and humidity; FoodKeeper to a home fridge. → *Decision:* They are two separate fields: home shelf life and commercial storage life. A commercial value is never used as a home value. *Why:* It avoids unrealistic promises to the user.
- **Chilling threshold and freezing point are often given as ranges.** They depend on variety, ripeness and dissolved sugars. → *Decision:* The highest end (the most cautious) is used and the range is kept when available. If damage occurs within a band (stone fruit 2-8 °C) no single threshold is given. *Why:* Cautious advice does not damage the produce.
- **HB66's summary table contains some typos (e.g. 1310 for radicchio) and many products are not measured at 5 °C.** PDF layout errors; chilling-sensitive products are not studied at low temperatures. → *Decision:* Order: Kader table class, then chapter values, then an estimate at 5 °C with HB66 Q10 values (marked as estimated). Clearly wrong values are not used. *Why:* Use the reference author's classification first.
- **Environmental footprints vary widely between studies and databases.** Different methods, countries, yields and system boundaries (field to farm gate, or up to consumption). → *Decision:* SU-EATABLE LIFE (harmonised median) is used with the number of studies and range; AGRIBALYSE only for the missing herbs, with its boundaries stated. *Why:* Values comparable between produce and transparent uncertainty.
- **Some texts written by merging several sources quoted durations or nutrients different from the structured data.** The texts drew on Italian popular sources, the data come from official databases. → *Decision:* Structured data prevail: storage labels and 'rich in / source of' lists were realigned with the data and EU claims. *Why:* The app must not say two different things about the same product.
- **For some produce a source has no exact entry.** International databases do not cover every Italian speciality (e.g. cutting chicory, turnip tops, corn salad). → *Decision:* The closest entry is used, always marked 'approximate' and stated in the record. *Why:* A declared approximate value is more useful than a gap, provided it is transparent.
- **A variety's common name may differ from its registered name.** Registers use the official denomination (e.g. 'Spadona' for Spadonino, 'Detroit 2' for Detroit). → *Decision:* The common name is shown and the registered name is given with the country of registration. *Why:* Readability for the user and verifiability on the register.
- **For the rice harvest the USDA calendar for Italy gives October-November, an FAO paper for Western Europe mid-September to late October.** The two sources cover different areas (Italy versus Western Europe) and years (2026 versus 2004); sowing matches (April-May). → *Decision:* The USDA calendar, specific to Italy, is used and the other indication is given in the product note. *Why:* The source most specific to the area prevails; no months are added by merging different areas.
- **In 4 cases out of 163 the European Commission calendar lists a product as harvested in a season when EUFIC has it out of season: raspberries in winter (Mediterranean zone); endive, green beans and kiwifruit in winter (temperate/continental zone).** The Commission gives an indicative, non-exhaustive list by season for the top producing countries, and its temperate zone does not match the EUFIC continental zone; EUFIC gives months from national calendars. → *Decision:* The EUFIC months stay; the Commission is used only as a check and the case is noted in the product record. *Why:* Monthly data is more precise than seasonal data; no month is added from a seasonal listing.
- **For shallot, BDA-IEO gives 445 µg of vitamin A per 100 g, USDA almost none.** The BDA-IEO value comes from an old USDA entry of 1992, which USDA itself later corrected; a pale bulb does not contain carotenes at the level of leafy vegetables. → *Decision:* Vitamin A is not shown for shallot. *Why:* A value withdrawn by its own original source is not reliable.
- **For prickly pear Orto da Coltivare gives the harvest in August and September; the Sicilian PDO specifications go on to December.** The garden calendar covers only the first flowering; in Sicily the first flowering is removed on purpose to get the later fruit, called bastardoni. → *Decision:* The PDO specifications Ficodindia dell'Etna and di San Cono are used: August to December. *Why:* They are official texts of the area where production is concentrated, and the Sicilian Region confirms them up to November.
- **For citron Slow Food and the ministerial calendar give October-December, Orto da Coltivare December-March, the Sicilian Region late October to late February.** The plant flowers several times and varieties ripen at different times; Slow Food describes only the Calabrian citron of Diamante. → *Decision:* The Sicilian Region is used: October to February. *Why:* It is an official source and its period covers nearly all the months of the others.
- **The ministerial calendar (Decree of 10 March 2020) agrees with the database for nearly all products, but adds months for romanesco (May-August), puntarelle (September-December and May), almonds and hazelnuts (from June) and olives.** The decree does not explain its method and is meant for canteens: it may count early crops, olives already processed and nuts still fresh. → *Decision:* The months of the decree are reported as a check (seasonality.italy_crosscheck) and do not change the season, except where there was no data or a single source and the month was next to it. For almonds and hazelnuts they are the months of the fresh product and count as season. *Why:* A list with no stated method cannot prevail over several agreeing sources or a documented harvest period.

Individual product-level cases remain recorded in `data_completeness.discrepancies` (1517 discrepancies between the draft and the sources) and in the `basis` and `note` fields.

## 6. How it was validated

Four levels of checks, all re-runnable.

### 6.1 Schema

`validate_db.py` checks the database against `data/schema.json` (types, required fields, allowed values, month and bilingual-text formats) plus some consistency checks (ids, water+macronutrient sum, image files present). Result: no data errors; the only remaining warnings concern image files.

### 6.2 Cross-checks against the sources

- **Botany**: scientific name compared across EPPO, WFO and GBIF; genus consistent with scientific name and UPOV code.
- **Varieties**: shown only if found in a source (source texts, Slow Food, EU Common Catalogue, with registered name and country).
- **PDO/PGI**: every designation checked on the EU eAmbrosia register (status and category).
- **Nutrition**: energy recomputed from macronutrients, %NRV and EU claims recomputed from the values, salt = sodium × 2.5.
- **Postharvest**: HB66 chapter values transcribed with their quote in `scripts/config/hb66_chapter_curated.json`; obvious typos in the summary table excluded.

### 6.3 Systematic item-by-item re-check

`audit_db.py` checks every record: consistency of energy/macronutrients, %NRV, EU claims, portions and per-portion footprints; seasonal states and months; harvest versus seasonality; min ≤ max ranges; chilling-injury thresholds and freezing points; home storage times versus commercial ones; storage location versus text labels; ethylene (producers, "keep away from"); respiration class versus perishability; compatibility group versus temperatures; botany; varieties; PDO/PGI; images and licences; source URLs; completeness of IT/EN texts and no Italian text in English fields. It also checks the metadata: every glossary entry bilingual and with registered sources, `see_also`, `field_help` and `help_refs` pointing to existing entries, every coded value present in the vocabulary, every source described.

Remaining data warnings (explained, not errors):

| Level | Product | Field | Detail |
|---|---|---|---|
| E | cavolo_nero_black_kale | macros_per_100g.sugars_g | sugars 0.99 > carbohydrates 0.3 |
| W | cipolla_invernale_winter_onion | storage_compatibility | group 3 (13-18 °C) but optimal temperature {'min': 0.0, 'max': 0.0} |
| W | fagiolino_green_bean | chilling_injury | optimal temperature {'min': 5.0, 'max': 7.5} below the injury threshold 7 °C |
| W | pastinaca_parsnip | italy_macro_areas.sud_isole | always out of season |
| W | melone_melon | storage_compatibility | group 1B at 0-2 °C but chill-sensitive below 5 °C |
| W | lampone_raspberry | ripening_type | non-climacteric but a strong ethylene producer |
| W | avocado_avocado | storage_compatibility | group 1B at 0-2 °C but chill-sensitive below 13 °C |
| W | orzo_barley | macros_per_100g | water+macros = 105.8 g/100 g |
| W | maracuja_passion_fruit | chilling_injury | optimal temperature {'min': 7.0, 'max': 10.0} below the injury threshold 10 °C |
| W | oliva_olive | chilling_injury | optimal temperature {'min': 5.0, 'max': 7.5} below the injury threshold 7 °C |

Explanation: in cavolo nero sugars > carbohydrates because of how USDA computes carbohydrates (by difference) → noted; barley slightly exceeds 105 g/100 g when summing water and macronutrients because of rounding in the CREA table; the "below optimal temperature" thresholds come from the end of HB66's lowest safe range; dry onion in group 3 and melon/avocado in group 1B are as in the HB66 compatibility table (groups for 7-day mixed storage, not optimal temperatures); the differences between labels and FoodKeeper for chilli pepper, banana and pomegranate are intentional (UC Davis guide, optimised for taste).

### 6.4 Template coverage and reproducibility

`template_coverage.py` checks, for each of the 62 fields of the original JSON template, how many products have verified data: 19 fields are complete for all 152 products (details in `data/template_coverage.json`). Finally, the last part of the pipeline was re-run from an earlier snapshot: the result matches the delivered database (the re-run also revealed and fixed an ordering dependency in the source register).

## 7. Recovered data and remaining gaps

Data recovered in the last phase, from the proposed sources:

- **Freezing point** (HB66's "highest freezing point", the highest temperature at which ice starts to form; for a range the upper, most cautious end is used): 43 products. The others have no value in their HB66 chapter.
- **Respiration class**: 125 products; 0 estimated at 5 °C from values measured at higher temperatures using HB66 Q10 values, flagged as estimated. Still without a class: cardoon, pumpkin, chestnut, rosemary, quince (no measured value).
- **Carbon footprint of culinary herbs**: 7 from AGRIBALYSE 3.1 (ADEME), with declared system boundaries (up to consumption, so not directly comparable with SU-EATABLE LIFE). Water footprint not taken from AGRIBALYSE, because it measures scarcity, not volume.
- **Italian seasonality for products missing from the calendars**: nectarine from peach (the calendars do not separate them; confirmed by the "Pesca e Nettarina di Romagna" PGI and EUFIC); black and white truffle from Law 752/1985, art. 6 (harvest periods); Caesar's mushroom from the Province of Cuneo mushroom sheet ("summer and early autumn"). Source in `seasonality.italy_source`.
- **Scope decisions (5 November)**: chard and leaf beet merged into "Chard" (same species and same CREA record); flat peach (pesca tabacchiera) added as a peach variety (Slow Food Ark of Taste); white truffle added as an exception to the inclusion rule (no CREA/BDA record: nutrition empty and declared). After the systematic review of excluded candidates (`data/excluded_candidates_report.md`) 44 products were added (all except bergamot, caper, sorrel, strawberry tree and purslane) even with incomplete fields: they were built with the same pipeline on a test database and then merged; where official data are missing the field stays empty and declared. For 33 of them Italian seasonality comes from specific sources read by hand (`config/italy_seasonality_curated.json`): Orto da Coltivare harvest periods, Slow Food sheets, Province of Cuneo mushroom sheets, the sour cherry PGI specification; snow pea and mirabelle reuse pea and plum (same species). For 4 of them nutrition comes from a USDA entry of a related product, declared as an approximation.
- **Estimates for zones without data** (decision of 6 November): many EUFIC zones are missing (the Pannonian zone covers Hungary only). `seasonality.estimates` holds, separate from the data, estimates from the neighbouring zone with the most similar climate (e.g. Pannonian <- Continental), marked with ≈ in the app and switchable off in Settings; an estimate always starts from real data. For exotic fruit, zones without data are "Not grown here". Method in `metadata.seasonality_estimates_method`.
- **European climate zones**: Alpine zone from the Austrian Ministry of Health calendar, the national source cited by EUFIC (2 products); Mediterranean zone explicitly derived from South and Islands seasonality (22 products). Provenance in `seasonality.eufic_zone_sources`.

Not recoverable from accessible sources (documented gaps):

- **Agricultural calendars of fruit, herbs and cereals by macro-area** (resolved on 2026-12-07, `apply_pending_verification.py`): months, spacing and exposure from Orto da Coltivare sheets, the Sicilian and Emilia-Romagna integrated production specifications and PDO/PGI specifications (harvest only, representative territory); rice in the North from the USDA FAS crop calendar for Italy (added on 2026-12-08). Draft values with no source were moved to `draft_legacy_values.json` and are now missing. Still missing: rice in the Centre and South; barley harvest and North/Centre sowing; oat Centre sowing and harvest; emmer North/South; buckwheat Centre/South; avocado and mango North/Centre; chestnut planting and growing parameters. The moon phase is never stored (traditional practice with no scientific basis).
- **Local varieties (Law 194/2015)**: there is no downloadable national list, only heterogeneous regional registers.
- **Missing Atlantic, Continental, Boreal and Pannonian zones**: they mostly concern products not grown there (citrus, persimmon, loquat, prickly pear); they stay empty.
- **Agronomic parameters of herbs and mushrooms (CREA-OF)**: not attempted in this phase.
- **Wild mushrooms and truffles**: no environmental footprint (wild harvest, no LCA study).

Gap map (fields without data):

| Field | Products | Which (first 10) |
|---|---|---|
| `ripening_and_storage.postharvest_physiology.freezing_point_c` | 99 | aglio, agretti, alchechengi, amarena, ananas, anguria, asparago, asparago, avocado, banana … |
| `seasonality.eufic_climatic_zones.pannonian` | 96 | agretti, alchechengi, amarena, ananas, anguria, arachide, arancia, asparago, avena, avocado … |
| `ripening_and_storage.postharvest_physiology.freezing_susceptibility` | 94 | aglio, agretti, alchechengi, amarena, ananas, anguria, asparago, basilico, bietola, broccolo … |
| `agricultural_calendar_italy.centro` | 85 | agretti, albicocca, alchechengi, amarena, arancia, asparago, avena, avocado, banana, broccolo … |
| `agricultural_calendar_italy.sud_isole` | 85 | agretti, albicocca, alchechengi, amarena, arancia, asparago, avena, avocado, banana, broccolo … |
| `agricultural_calendar_italy.nord` | 84 | agretti, albicocca, alchechengi, amarena, arancia, asparago, avena, avocado, banana, broccolo … |
| `ripening_and_storage.postharvest_physiology.estimated_shelf_life_days` | 74 | agretti, alchechengi, amarena, arachide, avena, banana, basilico, bietola, cachi, cardo … |
| `seasonality.eufic_climatic_zones.boreal` | 72 | agretti, alchechengi, amarena, ananas, arachide, asparago, avena, banana, basilico, bietola … |
| `nutrition_and_sustainability.edible_parts.edible` | 69 | aglio, albicocca, alchechengi, amarena, ananas, arancia, avocado, banana, basilico, cachi … |
| `italian_varieties_and_territories.notable_varieties` | 69 | agretti, alchechengi, amarena, ananas, arachide, asparago, avena, broccolo, cardoncello, carruba … |
| `seasonality.eufic_climatic_zones.mountain` | 67 | agretti, alchechengi, amarena, ananas, arachide, arancia, asparago, avena, avocado, banana … |
| `agricultural_calendar_italy.agronomic_params` | 62 | agretti, alchechengi, amarena, asparago, avena, avocado, broccolo, carruba, castagna, cavolo … |
| `production_italy` | 58 | agretti, alchechengi, ananas, asparago, broccolo, cardo, cardoncello, cavolo, cavolo, cavolo … |
| `seasonality.eufic_climatic_zones.atlantic` | 57 | agretti, alchechengi, amarena, arachide, asparago, avena, basilico, broccolo, cachi, cardo … |
| `seasonality.eufic_climatic_zones.continental` | 50 | agretti, alchechengi, ananas, arachide, asparago, avena, avocado, banana, basilico, broccolo … |
| `nutrition_and_sustainability.edible_parts` | 45 | agretti, asparago, avena, broccolo, cardoncello, carruba, castagna, cavolo, cece, cedro … |
| `botany.upov_note` | 44 | agretti, alchechengi, amarena, asparago, broccolo, cardoncello, carruba, cavolo, cedro, chinotto … |
| `ripening_and_storage.ethylene_compatibility.sensitive_to_ethylene` | 42 | agretti, alchechengi, ananas, cardo, carruba, castagna, cavolo, chinotto, cicerchia, clementine … |
| `seasonality.eufic_climatic_zones.mediterranean` | 38 | agretti, amarena, asparago, cardoncello, cedro, chinotto, cicerchia, cocco, daikon, erba … |
| `seasonality.italy_national` | 32 | arachide, avena, basilico, cardo, cavolo, cavolo, cece, cicoria, cipolla, daikon … |
| `ripening_and_storage.postharvest_physiology.chilling_injury` | 31 | agretti, albicocca, alchechengi, asparago, cardo, carruba, castagna, cavolo, cicerchia, clementine … |
| `nutrition_and_sustainability.edible_portion_percentage` | 27 | alchechengi, broccolo, cardoncello, cavolo, cavolo, cavolo, cedro, chinotto, cicerchia, giuggiola … |
| `ripening_and_storage.ethylene_compatibility.ethylene_production_class` | 23 | agretti, alchechengi, cardo, carruba, castagna, cavolo, chinotto, cicerchia, cima, gelso … |
| `ripening_and_storage.postharvest_physiology.optimal_temperature_c` | 23 | agretti, alchechengi, amarena, asparago, cardo, carruba, cavolo, cedro, chinotto, cicerchia … |
| `nutrition_and_sustainability.macros_per_100g.starch_g` | 22 | alchechengi, broccolo, cavolo, cavolo, cavolo, cedro, chinotto, cicerchia, giuggiola, lampascioni … |
| `agricultural_calendar_italy.cultivation_notes` | 22 | amarena, asparago, broccolo, carruba, cavolo, chinotto, cicerchia, cipollotto, cocco, daikon … |
| `ripening_and_storage.ethylene_compatibility.produces_ethylene` | 21 | agretti, alchechengi, cardo, carruba, castagna, chinotto, cicerchia, gelso, giuggiola, lampascioni … |
| `ripening_and_storage.postharvest_physiology.optimal_humidity_percent` | 21 | agretti, alchechengi, amarena, cardo, carruba, cedro, chinotto, cicerchia, crescione, erba … |
| `nutrition_and_sustainability.protein_reference.claim_note` | 18 | amarena, carruba, cocco, giuggiola, mandorla, mirabella, mirtillo, navone, nocciola, noce … |
| `ripening_and_storage.ethylene_compatibility.compatibility_notes` | 18 | agretti, alchechengi, carruba, chinotto, cicerchia, gelso, giuggiola, lampascioni, mela, nespola … |

## 8. Caveats for use in the app

- **Non-Italian sources**: storage (USDA HB66, FoodKeeper, UC Davis), bioactive compounds (USDA, Phenol-Explorer) and some micronutrients come from US or international sources; the main nutrition data are CREA or BDA-IEO.
- **Storage times**: home storage time (FoodKeeper) and commercial storage time (HB66) are separate fields; the app must show users the former.
- **Environmental footprints**: literature medians with high variability; the low/medium/high thresholds are an app convention, declared in `basis`.
- **Polyphenols**: indicative values per 100 g of raw product. Phenol-Explorer: non-commercial use, cite the source.
- **EU claims**: computed on raw product per 100 g (Reg. (EC) 1924/2006); the protein claim for low-energy produce is put into context with LARN.
- **PAT**: linked by keywords; also includes processed products.
- **Texts**: rewritten by merging several sources and realigned with the data; some descriptive sentences (curiosities, culinary uses) are general knowledge.

## 9. Status per product

| Product | Category | Sources | Help entries | To verify | Missing | N/A | Warnings |
|---|---|---|---|---|---|---|---|
| Barley | Cereals | 26 | 4 | 0 | 20 | 24 | 1 |
| Buckwheat | Cereals | 19 | 4 | 0 | 28 | 29 | 0 |
| Durum Wheat | Cereals | 25 | 5 | 0 | 19 | 25 | 0 |
| Emmer Wheat (Farro) | Cereals | 18 | 6 | 0 | 29 | 28 | 0 |
| Oat | Cereals | 20 | 3 | 0 | 26 | 23 | 0 |
| Rice | Cereals | 25 | 5 | 0 | 28 | 24 | 0 |
| Basil | Herbs and spices | 27 | 5 | 0 | 10 | 22 | 0 |
| Chili Pepper | Herbs and spices | 26 | 5 | 0 | 9 | 16 | 0 |
| Chives | Herbs and spices | 17 | 2 | 0 | 28 | 18 | 0 |
| Mint | Herbs and spices | 23 | 3 | 0 | 22 | 24 | 0 |
| Oregano | Herbs and spices | 19 | 2 | 0 | 11 | 38 | 0 |
| Parsley | Herbs and spices | 29 | 4 | 0 | 3 | 21 | 0 |
| Rosemary | Herbs and spices | 25 | 3 | 0 | 21 | 25 | 0 |
| Saffron | Herbs and spices | 16 | 3 | 0 | 38 | 23 | 0 |
| Sage | Herbs and spices | 22 | 3 | 0 | 24 | 26 | 0 |
| Thyme | Herbs and spices | 24 | 3 | 0 | 22 | 24 | 0 |
| Almond | Fruit | 22 | 5 | 0 | 30 | 16 | 0 |
| Apple | Fruit | 34 | 6 | 0 | 10 | 7 | 0 |
| Apricot | Fruit | 33 | 6 | 0 | 11 | 11 | 0 |
| Avocado | Fruit | 26 | 4 | 0 | 14 | 24 | 1 |
| Banana | Fruit | 24 | 4 | 0 | 10 | 22 | 0 |
| Blackberry | Fruit | 28 | 4 | 0 | 12 | 10 | 0 |
| Blackcurrant | Fruit | 21 | 2 | 0 | 25 | 17 | 0 |
| Blueberry | Fruit | 30 | 6 | 0 | 5 | 10 | 0 |
| Cape Gooseberry | Fruit | 13 | 1 | 0 | 44 | 13 | 0 |
| Carob | Fruit | 14 | 2 | 0 | 50 | 10 | 0 |
| Cherry | Fruit | 33 | 7 | 0 | 11 | 10 | 0 |
| Chestnut | Fruit | 26 | 5 | 0 | 36 | 12 | 0 |
| Chinotto | Fruit | 13 | 4 | 0 | 53 | 10 | 0 |
| Citron | Fruit | 16 | 5 | 0 | 44 | 11 | 0 |
| Clementine | Fruit | 30 | 6 | 0 | 17 | 7 | 0 |
| Coconut | Fruit | 17 | 3 | 0 | 46 | 9 | 0 |
| Elderberry | Fruit | 17 | 3 | 0 | 42 | 12 | 0 |
| Fig | Fruit | 31 | 4 | 0 | 14 | 12 | 0 |
| Gooseberry | Fruit | 19 | 2 | 0 | 35 | 13 | 0 |
| Grapefruit | Fruit | 31 | 4 | 0 | 21 | 9 | 0 |
| Hazelnut | Fruit | 22 | 6 | 0 | 32 | 15 | 0 |
| Jujube | Fruit | 16 | 2 | 0 | 50 | 13 | 0 |
| Kiwifruit | Fruit | 33 | 5 | 0 | 16 | 14 | 0 |
| Lemon | Fruit | 35 | 6 | 0 | 14 | 6 | 0 |
| Lime | Fruit | 22 | 3 | 0 | 30 | 7 | 0 |
| Lingonberry | Fruit | 17 | 5 | 0 | 37 | 12 | 0 |
| Loquat | Fruit | 24 | 4 | 0 | 21 | 20 | 0 |
| Lychee | Fruit | 20 | 3 | 0 | 30 | 13 | 0 |
| Mandarin | Fruit | 33 | 6 | 0 | 16 | 7 | 0 |
| Mango | Fruit | 25 | 5 | 0 | 28 | 12 | 0 |
| Medlar | Fruit | 10 | 1 | 0 | 57 | 13 | 0 |
| Melon (Cantaloupe) | Fruit | 31 | 7 | 0 | 3 | 7 | 1 |
| Mirabelle Plum | Fruit | 16 | 3 | 0 | 34 | 10 | 0 |
| Mulberry | Fruit | 17 | 2 | 0 | 27 | 18 | 0 |
| Nectarine | Fruit | 26 | 6 | 0 | 27 | 5 | 0 |
| Olive | Fruit | 20 | 5 | 0 | 31 | 19 | 1 |
| Orange | Fruit | 33 | 6 | 0 | 12 | 7 | 0 |
| Papaya | Fruit | 22 | 4 | 0 | 11 | 31 | 0 |
| Passion Fruit | Fruit | 19 | 3 | 0 | 10 | 31 | 1 |
| Peach | Fruit | 37 | 7 | 0 | 12 | 7 | 0 |
| Pear | Fruit | 33 | 4 | 0 | 11 | 9 | 0 |
| Persimmon | Fruit | 27 | 5 | 0 | 17 | 15 | 0 |
| Pineapple | Fruit | 22 | 3 | 0 | 10 | 31 | 0 |
| Pistachio | Fruit | 23 | 6 | 0 | 28 | 14 | 0 |
| Plum | Fruit | 33 | 6 | 0 | 11 | 6 | 0 |
| Pomegranate | Fruit | 30 | 5 | 0 | 13 | 13 | 0 |
| Prickly Pear | Fruit | 26 | 5 | 0 | 23 | 18 | 0 |
| Quince | Fruit | 25 | 2 | 0 | 26 | 13 | 0 |
| Raspberry | Fruit | 32 | 6 | 0 | 11 | 10 | 1 |
| Redcurrant | Fruit | 28 | 4 | 0 | 11 | 15 | 0 |
| Sour Cherry | Fruit | 23 | 5 | 0 | 33 | 11 | 0 |
| Strawberry | Fruit | 34 | 6 | 0 | 5 | 9 | 0 |
| Table Grape | Fruit | 34 | 6 | 0 | 10 | 14 | 0 |
| Walnut | Fruit | 23 | 6 | 0 | 29 | 15 | 0 |
| Watermelon | Fruit | 31 | 6 | 0 | 3 | 8 | 0 |
| Black Truffle | Mushrooms | 13 | 3 | 0 | 13 | 44 | 0 |
| Button Mushroom | Mushrooms | 21 | 4 | 0 | 5 | 37 | 0 |
| Caesar's Mushroom | Mushrooms | 14 | 2 | 0 | 10 | 35 | 0 |
| Chanterelle | Mushrooms | 16 | 4 | 0 | 9 | 33 | 0 |
| King Oyster Mushroom | Mushrooms | 14 | 5 | 0 | 14 | 36 | 0 |
| Morel | Mushrooms | 14 | 3 | 0 | 10 | 33 | 0 |
| Oyster Mushroom | Mushrooms | 21 | 4 | 0 | 6 | 37 | 0 |
| Porcini Mushroom | Mushrooms | 20 | 4 | 0 | 7 | 34 | 0 |
| Shiitake | Mushrooms | 14 | 3 | 0 | 16 | 36 | 0 |
| White Truffle | Mushrooms | 10 | 4 | 0 | 25 | 42 | 0 |
| Artichoke | Vegetables | 35 | 7 | 0 | 3 | 12 | 0 |
| Arugula (Rocket) | Vegetables | 23 | 4 | 0 | 8 | 17 | 0 |
| Asparagus | Vegetables | 35 | 5 | 0 | 1 | 10 | 0 |
| Beetroot | Vegetables | 29 | 4 | 0 | 1 | 13 | 0 |
| Belgian Endive | Vegetables | 20 | 3 | 0 | 16 | 10 | 0 |
| Bell Pepper | Vegetables | 33 | 7 | 0 | 3 | 7 | 0 |
| Black Kale (Lacinato) | Vegetables | 26 | 4 | 0 | 6 | 11 | 1 |
| Black Salsify | Vegetables | 14 | 5 | 0 | 24 | 16 | 0 |
| Broad Bean (Fava Bean) | Vegetables | 30 | 5 | 0 | 5 | 14 | 0 |
| Broccoli | Vegetables | 29 | 4 | 0 | 1 | 12 | 0 |
| Brussels Sprouts | Vegetables | 26 | 3 | 0 | 1 | 12 | 0 |
| Cabbage | Vegetables | 30 | 4 | 0 | 0 | 12 | 0 |
| Cardoon | Vegetables | 21 | 4 | 0 | 25 | 12 | 0 |
| Carrot | Vegetables | 34 | 7 | 0 | 0 | 12 | 0 |
| Cauliflower | Vegetables | 32 | 6 | 0 | 1 | 11 | 0 |
| Celeriac | Vegetables | 24 | 5 | 0 | 11 | 14 | 0 |
| Celery | Vegetables | 33 | 7 | 0 | 0 | 12 | 0 |
| Chard | Vegetables | 29 | 5 | 0 | 5 | 12 | 0 |
| Chayote | Vegetables | 12 | 1 | 0 | 37 | 14 | 0 |
| Chickpea | Vegetables | 19 | 3 | 0 | 9 | 33 | 0 |
| Chicory | Vegetables | 21 | 3 | 0 | 9 | 13 | 0 |
| Chinese Cabbage | Vegetables | 17 | 3 | 0 | 23 | 15 | 0 |
| Common Bean | Vegetables | 27 | 6 | 0 | 5 | 10 | 0 |
| Corn Salad (Lamb's Lettuce) | Vegetables | 18 | 2 | 0 | 6 | 14 | 0 |
| Cucumber | Vegetables | 30 | 5 | 0 | 3 | 10 | 0 |
| Curly Endive | Vegetables | 23 | 3 | 0 | 26 | 10 | 0 |
| Daikon | Vegetables | 16 | 3 | 0 | 34 | 18 | 0 |
| Eggplant (Aubergine) | Vegetables | 33 | 8 | 0 | 0 | 6 | 0 |
| Escarole | Vegetables | 24 | 3 | 0 | 25 | 10 | 0 |
| Fennel | Vegetables | 29 | 5 | 0 | 6 | 14 | 0 |
| Garlic | Vegetables | 35 | 6 | 0 | 3 | 18 | 0 |
| Grass Pea | Vegetables | 9 | 2 | 0 | 67 | 9 | 0 |
| Green Bean (Snap Bean) | Vegetables | 30 | 6 | 0 | 1 | 10 | 1 |
| Head Lettuce | Vegetables | 31 | 7 | 0 | 1 | 11 | 0 |
| Horseradish | Vegetables | 12 | 4 | 0 | 35 | 20 | 0 |
| Jerusalem Artichoke (Sunchoke) | Vegetables | 19 | 3 | 0 | 9 | 23 | 0 |
| Kohlrabi | Vegetables | 21 | 4 | 0 | 4 | 15 | 0 |
| Leaf Lettuce | Vegetables | 31 | 6 | 0 | 3 | 11 | 0 |
| Leek | Vegetables | 29 | 5 | 0 | 2 | 13 | 0 |
| Lentil | Vegetables | 23 | 4 | 0 | 9 | 32 | 0 |
| Okra | Vegetables | 16 | 4 | 0 | 18 | 19 | 0 |
| Parsnip | Vegetables | 21 | 4 | 0 | 5 | 20 | 1 |
| Pea | Vegetables | 30 | 3 | 0 | 3 | 14 | 0 |
| Peanut | Vegetables | 21 | 2 | 0 | 9 | 26 | 0 |
| Potato | Vegetables | 34 | 5 | 0 | 0 | 8 | 0 |
| Pumpkin (Winter Squash) | Vegetables | 32 | 6 | 0 | 3 | 9 | 0 |
| Puntarelle | Vegetables | 18 | 5 | 0 | 19 | 17 | 0 |
| Radicchio | Vegetables | 28 | 5 | 0 | 6 | 11 | 0 |
| Radish | Vegetables | 31 | 4 | 0 | 2 | 14 | 0 |
| Red Cabbage | Vegetables | 26 | 4 | 0 | 23 | 8 | 0 |
| Rhubarb | Vegetables | 14 | 1 | 0 | 27 | 14 | 0 |
| Romanesco | Vegetables | 17 | 4 | 0 | 32 | 12 | 0 |
| Saltwort (Agretti) | Vegetables | 15 | 2 | 0 | 34 | 14 | 0 |
| Samphire | Vegetables | 11 | 2 | 0 | 49 | 15 | 0 |
| Savoy Cabbage | Vegetables | 26 | 4 | 0 | 2 | 12 | 0 |
| Shallot | Vegetables | 23 | 5 | 0 | 4 | 17 | 0 |
| Snow Pea | Vegetables | 19 | 3 | 0 | 35 | 11 | 0 |
| Spinach | Vegetables | 31 | 4 | 0 | 2 | 13 | 0 |
| Spring Onion | Vegetables | 23 | 5 | 0 | 28 | 13 | 0 |
| Summer Onion | Vegetables | 30 | 6 | 0 | 0 | 11 | 0 |
| Swede | Vegetables | 14 | 4 | 0 | 35 | 16 | 0 |
| Sweet Corn | Vegetables | 24 | 5 | 0 | 5 | 14 | 0 |
| Sweet Potato | Vegetables | 20 | 4 | 0 | 23 | 14 | 0 |
| Tassel Hyacinth Bulbs | Vegetables | 6 | 2 | 0 | 69 | 11 | 0 |
| Tomato | Vegetables | 31 | 7 | 0 | 5 | 7 | 0 |
| Turnip | Vegetables | 23 | 5 | 0 | 3 | 15 | 0 |
| Turnip Greens (Broccoli Rabe) | Vegetables | 25 | 4 | 0 | 10 | 17 | 0 |
| Watercress | Vegetables | 19 | 2 | 0 | 25 | 14 | 0 |
| Wild Asparagus | Vegetables | 16 | 4 | 0 | 31 | 12 | 0 |
| Winter Onion | Vegetables | 29 | 7 | 0 | 1 | 10 | 1 |
| Zucchini (Summer Squash) | Vegetables | 31 | 5 | 0 | 2 | 10 | 0 |

## 10. Reproducibility and files

- `data/database.json` – the database; `data/schema.json` – the schema; `data/database_guide.md` – the field guide.
- `data/draft_legacy_values.json` – draft values removed from the app (the original draft itself is not published).
- `data/audit_findings.json`, `data/template_coverage.json` – results of the checks.
- `data/raw/` – copies of the downloaded sources (not published); `scripts/config/` – curated configurations with quotes; `scripts/texts/` – IT/EN texts.
- `scripts/` – the pipeline, order in `scripts/README.md`.
