# Database review – 2026-12-29

Full re-check of the database (v1.3.0 content plus the corrections listed here, published as v1.4.0): internal logic, every value against its source,
and the accessibility and reliability of the 66 sources. The decisions and expansions that came out of it were applied on the same day
(sections 5 and 6). Reproducible with `scripts/check_links.py`, `scripts/review_db.py`, `scripts/apply_review_fixes.py` and
`scripts/apply_expansions.py`.

## 1. Verdict

The database is sound. Almost all values match their sources exactly; the errors found came from **how a few values were
processed**, not from invented or wrongly copied data. They fell into three families:

1. **Units and names**: vitamin A was missing in 17 products and halved in 17 others.
2. **Order of the steps**: the curves of strawberry, raspberry, blueberry and blackberry had been drawn on draft harvest months
   that were replaced later; the "compatible" lists were older than the ethylene correction.
3. **Texts not updated after a decision**: notes saying "no peak" beside an estimated peak, an old method text.

The weakest part is not accuracy but **coverage**: Italian seasonality rests on a few popular calendars, and garden data
rest mostly on one author. Two official checks now stand beside them: harvest months from PDO/PGI specifications and Sicilian rules
(31 products) and the ministerial calendar for public catering (81 products, 70 of them in full agreement).

## 2. What was checked

| Block | Values compared | Result |
|---|---|---|
| Nutrition | 3,853 | Match, after the vitamin A corrections |
| Seasonality | 27,718 | EUFIC months and zones: no differences. Italian curves corrected for 17 products, added for 4 |
| Storage and ethylene | 5,540 | Match; 64 contradictory listings and 3 classes corrected |
| Footprint | 482 | SU-EATABLE LIFE values match; the 7 herbs from AGRIBALYSE were not re-checked by the script |
| Production (ISTAT) | 1,450 | No differences |
| Botany | 608 | Match; one declared difference of family (section 3) |
| Varieties, PDO/PGI, PAT | 1,831 | All existing designations are registered; 5 new ones added |
| Bioactive compounds | 537 | Match |
| Images | 935 | Files and credits consistent; one licence corrected, one duplicate removed |
| Texts and metadata | 10,596 | Decimal commas, notes and links corrected |

Live comparison with the sites (not only with the saved copies): EUFIC map identical; all 106 CREA sheets in use identical (2,171
values); 30 BDA-IEO sheets identical (1,916 values); 128 of 128 USDA codes exist; eAmbrosia register refreshed (924 Italian entries).

**Links:** 2,195 addresses tested, 1,728 answer normally. The other 467 are mostly blocks against scripts (World Flora Online,
USDA, UC Davis, Unsplash) or pages built by JavaScript (USDA FoodData Central); codes and photos were checked through the APIs where
one exists. Truly changed: the LARN page (replaced, see section 5) and two moved pages (updated).

## 3. Part by part

### Nutrition
CREA first, BDA-IEO to fill the gaps, USDA only when both are missing: the order is right, and the check found no exception.
Of the vitamin and mineral values, 83% come from the two Italian tables.
- **Corrected:** vitamin A added in 17 products (e.g. sweet potato 655 µg, corn salad 709, watercress 420, chives 383); 17 USDA values
  converted from RAE to retinol equivalents, the unit of the label (black kale 241 → 481 µg). Claims and texts follow.
- **Corrected:** 4 edible portions left from the draft with no source (black kale, kohlrabi, parsnip, Jerusalem artichoke) are now empty.
- **Conflict documented:** shallot, 445 µg of vitamin A in BDA-IEO against almost none in USDA today; not shown.
- **Known oddities of the sources, left as they are:** black kale sugars exceed available carbohydrates (USDA subtracts fibre);
  water plus nutrients is 77 g for garlic and slightly above 100 g for barley, emmer, pumpkin and oregano.

### Seasonality
The voting rule is applied correctly. Its limit is the voters: WWF, Greenpeace and Altroconsumo state no method, their independence
from each other is not documented, and they partly describe the market rather than the harvest. Aligning perishable produce to the harvest is therefore the right choice.
- **Corrected:** strawberry (April–July everywhere), raspberry (June–October), blueberry (May–September), blackberry and mint; national
  curves of cucumber and aubergine, which had winter peaks or months that no area had.
- **Corrected:** verified harvest months next to the season but marked "out of season" are now early or end of season (apricot, chestnut,
  pomegranate, mandarin, cape gooseberry; peach, grape, mango and kiwi in the South).
- **Corrected:** coconut is no longer "in season in Italy": it is imported.
- **Corrected:** the Mediterranean zone derived from Southern Italy now equals it (it was a copy of an older version).
- **Added:** Italian season and garden calendar of celeriac, quince, redcurrant and prickly pear.
- **Still weak:** for single-source products the peak is an estimate; the source note now says so.

### Storage and ethylene
USDA HB66 and UC Davis are the best references available; FoodKeeper translates them to the home. Differences between professional and home
advice (cucumber, peppers) are already explained as a conflict.
- **Corrected:** products listed both as compatible and to be kept apart; perishability class of apricot, pear and plum; fig as an
  ethylene producer; duplicated kiwi note; missing English notes for tomato and melon.
- **Not verified one by one:** 17 quotations from HB66 are not found letter by letter (formatting differences or summaries).

### Garden calendar and production
ISTAT data are exact. The calendar depends largely on Orto da Coltivare: good and practical, but one author at garden scale. Official regional and
PDO/PGI documents cover few products. Escarole stays empty: its sheet gives a harvest from June with sowing from July.

### Botany, varieties and territories
Names agree with World Flora Online, EPPO and GBIF. Beet, chard and spinach are placed in Amaranthaceae (APG system) while World Flora Online
uses Chenopodiaceae: both are in use.
- **Added:** Cicoria puntarelle molfettese PGI, Oliva Alta Daunia PDO, La Bella della Daunia PDO, Peperoncino di Calabria PGI, Fragola
  della Basilicata PGI. The register no longer states a product class for new entries; the script now handles this.

### Compounds and footprint
Values match, but they are literature averages: useful for comparing products, not for exact intakes. Beta-carotene is now listed for 85 products (BDA-IEO gives it as equivalents, USDA as the pure compound). 24 products have no compound data and
24 have no footprint; no reliable value was found in the sources in use.

### Images
Every photo has a source and a licence. One celery photo was credited as CC BY instead of CC BY-SA; two authors are unknown on Wikimedia
Commons itself (celery 06, avocado 10).

### Texts, glossary and metadata
IT and EN agree. 19 source conflicts are documented; prickly pear harvest, citron harvest and the ministerial calendar are the latest. Every source now has a licence note; for three
(Bio Suisse, Biblioteca Bertoliana, NaturaSì) the note says that no licence was found.

## 4. The sources

Grades are a judgement of this review: **A** official, legal or peer-reviewed reference (40); **B** authoritative or well-curated, with a limit
to keep in mind (18); **C** popular or secondary, to be used only together with others (8). "Products" is the number of records citing it.

| Source (key) | Grade | Products | Access on 2026-12-29 | Main limit |
|---|---|---|---|---|
| `crea` | A | 108 | Open, 106 used sheets re-read, identical | Some sheets have few micronutrients; older analyses |
| `bda_ieo` | A | 120 | Open, sample of 30 sheets identical | Compilation: part of its values comes from old foreign tables (see shallot) |
| `usda_fdc` | A | 135 | Open through API and CSV; pages need JavaScript | American samples; vitamin A in another unit (RAE) |
| `usda_sr28` | A | 104 | Blocks scripts; local copy | Superseded release, used only for the discarded parts |
| `usda_sr_legacy_doc` | A | – | Blocks scripts | Documentation only |
| `reg_1924_2006` | A | 145 | Open | None |
| `reg_1169_2011` | A | 152 | Open | None |
| `reg_1169_2011_energy` | A | – | Open | None |
| `fao_fnp77` | A | – | Open | Method reference only |
| `larn_sinu` | A | 144 | Open at a new address; local PDF identical to the published one | Summary tables only; the full volume is sold |
| `englyst_1994_nsp` | A | – | Publisher blocks scripts; DOI resolves | One article, used in one glossary entry |
| `usda_hb66` | A | 132 | Blocks scripts; local PDF | Professional storage, not the home fridge; some data from the 1990s |
| `uc_davis` | A | 80 | Browser only (blocks scripts) | Professional storage; no declared licence |
| `uc_davis_storing_guide` | A | 106 | Open at a new address (updated) | Home advice by group, few exact durations |
| `usda_foodkeeper` | A | 119 | Browser only | American home habits; some entries cover a group of products |
| `eu_commission_fv_calendar` | A | 50 | Open | Only the season, three broad zones: used as a check |
| `austria_gesundheitsportal` | A | 2 | Open | Two products |
| `bur_emilia_romagna_amarene` | A | 1 | Open | Official act, one territory |
| `legge_752_1985` | A | 2 | Open | Legal picking periods, not biological ones |
| `regione_sicilia_dpi` | A | 22 | Open; local PDF | One region |
| `regione_er_dpi` | A | 4 | Open; local PDF | One region |
| `dop_igp_specifications` | A | 22 | Open through API; local PDF | One territory taken for a macro-area (declared) |
| `dm_cam_2020` | A | 81 | Open | Written for public catering; it does not state its method, and some months describe availability |
| `mapa_calendario` | A | 12 | Open | Spain only; shares of the national harvest, turned into months with a 5% threshold |
| `istat_coltivazioni` | A | 94 | Open (SDMX API) | No data for minor crops |
| `efsa_crop_phenology` | A | 2 | Blocks scripts; local copy | Few Italian observations; share-alike licence (CC BY-SA) |
| `jrc_agri4cast_crop_calendars` | A | 2 | Portal temporarily unavailable; local copy | Login needed; used as a check |
| `jrc_agri4cast_crop_stats` | A | 2 | Portal temporarily unavailable; local copy | Login needed; used as a check |
| `eppo` | A | 150 | Open (API) | No code for chayote and tassel hyacinth |
| `wfo` | A | 142 | Blocks scripts; checked on saved answers | Family of beet, chard and spinach differs from APG |
| `gbif` | A | 10 | Open (API) | Mushrooms only |
| `eambrosia` | A | 50 | Open (API) | New entries no longer carry a product class (now handled) |
| `masaf_pat` | A | 117 | Open | Free names: matching by name leaves 327 of the 1,636 entries examined unlinked |
| `eu_plant_variety_portal` | A | 75 | Open (form) | Counts read on 2026-11-05 |
| `usda_flavonoids` | A | 96 | Blocks scripts; local copy | Values pooled from many studies: indicative |
| `phenol_explorer` | A | 85 | Open | Non-commercial use only; literature averages |
| `su_eatable_life` | A | 128 | Open (article and dataset) | World averages, wide ranges; proxies for some products |
| `agribalyse` | A | 7 | Open | French consumption, different boundaries: herbs only |
| `iss_istisan_09_47` | A | 1 | Open | Broad bean warning only |
| `eea_biogeo` | A | – | Open | Zones simplified to one per country |
| `ieo_smartfood_portions` | B | 152 | Open | Practical re-edition of the LARN portions |
| `eufic_map` | B | 114 | Open, data identical to the saved copy | Per country, not per zone; month steps; national sources of uneven quality |
| `eufic_national` | B | – | Open | Index of the national sources |
| `eufic_article` | B | – | Open | Popular article, context only |
| `verbraucherzentrale_saisonkalender` | B | 8 | Open at a new address (updated) | No open licence: only the months are used |
| `interfel_calendrier` | B | 7 | Open | Trade body; no open licence: only the months are used |
| `biosuisse` | B | 70 | Open; local PDF | Switzerland: compared, never voted for Italy |
| `ortodacoltivare` | B | 110 | Open | One expert author, kitchen-garden scale; box and text of a sheet sometimes differ |
| `slow_food` | B | 34 | Open | Curated by an association; harvest periods are local |
| `provincia_cuneo_funghi` | B | 5 | Open | One province, wild mushrooms |
| `usda_fas_ipad` | B | 3 | Blocks scripts; local copy | Chart read by hand |
| `usda_fas_gain` | B | 1 | Server timed out; local copy | One report of 2017 |
| `fao_rice_conference` | B | – | Open | 2004, comparison only |
| `wikimedia` | B | 143 | Open (API) | Licence set by the uploader: one was wrong, fixed |
| `pixabay` | B | 120 | Open (API) | Subject not verified by the site |
| `unsplash` | B | 53 | API, 50 of 53 photos checked (hourly limit) | Subject not verified by the site |
| `inaturalist` | B | 1 | One page blocks scripts | One product |
| `regional` | B | – | Open | Context only |
| `ajpcr_2018_scorzonera_inulin` | C | – | DOI resolves | Minor journal, one article, used in one explanation |
| `wwf` | C | 60 | Open; local PDF | Popular calendar, no method stated |
| `greenpeace` | C | 54 | Open; local PDF | Popular calendar, no method stated |
| `altroconsumo` | C | 65 | Open | Popular; mixes season and availability; protected texts (facts only) |
| `my_personaltrainer` | C | 109 | Open | Popular site; protected texts (facts only) |
| `naturasi` | C | 1 | Open | Retailer page, one product |
| `rivista_di_agraria` | C | 1 | Open | Online magazine, one product |
| `biblioteca_bertoliana` | C | 1 | Open | Library leaflet, one product |

Nutrition and professional storage never rest on C sources. The Italian season of 3 products does: red cabbage, tassel hyacinth
and king oyster mushroom. Romanesco, loquat, grapefruit and spring onion are now also covered by the ministerial calendar.

## 5. Decisions taken (2026-12-29)

1. **Lychee and lime:** Italian season not applicable, like the other exotic fruit.
2. **Dried pulses, nuts and carob:** in season at harvest, "From Storage" in the other months, like cereals. Oat (North, Centre), emmer (North,
   South), buckwheat and rice (Centre, South) keep a full-year season because no harvest source was found.
3. **ISMEA and USDA ARS Image Gallery** removed from the source list.
4. **Fresh almonds and hazelnuts:** in season also in June to August (almond) and June to July (hazelnut), the months of the ministerial calendar. That
   they refer to the fresh product is the owner's knowledge: the decree does not say it, and no published source was found.
5. **LARN:** the tables in use were already those of the 5th revision (2024): the local file is identical to the one SINU publishes in its
   [supplementary material](https://sinu.it/materiale-supplementare-larn/). The official portions document (2025 update) agrees with every portion in the
   database; the household measures for nuts now come from it. Carob, which LARN does not list, moves from the fresh-fruit portion (150 g) to the
   dried-fruit one (30 g, approximated). Only the citation and the link were wrong. For people over 65, 1.1 g/kg is
   a dietary target (SDT), not a reference intake.

## 6. Expansions carried out

| Expansion | Result |
|---|---|
| Second Italian harvest source | 52 quoted harvest periods for 31 products (34 from PDO/PGI specifications, 18 from the Sicilian rules), in `harvest_evidence`; 31 agree fully with the calendar, 21 have at least one month more. Ministerial calendar for 81 products, in `italy_crosscheck`. Neither votes |
| Harvest months from quotations | Filled for 13 products, among them swede, tassel hyacinth, grass pea, sour cherry, chinotto, carob, wild asparagus, citron and prickly pear. Spring onion has only a season, no harvest months |
| Beta-carotene | Listed for 85 products |
| EUFIC "mangold" | Croatia and Germany added to Swiss chard |
| Products without a season | Filled: escarole, curly endive, Belgian endive, gooseberry, king oyster mushroom (South only). Still estimates: Chinese cabbage, daikon, lingonberry, elderberry, shiitake |
| National calendars | Spain (12 products, Mediterranean zone) and Switzerland (9, Alpine zone). Belgium and Denmark add nothing; Finland mixes imports; Sweden gives seasons only; no official monthly calendar found for Hungary, the Netherlands and Poland |
| Licence notes | Complete for all 66 sources |

**Where the ministerial calendar has months the database does not** (11 products): cardoon, summer and winter onion, green bean, chestnut, strawberry,
raspberry, pear, romanesco, puntarelle, olive. The database keeps its own months.

## 7. Limits of this review

- World Flora Online blocks scripts: names were compared with the saved answers, not with the site today.
- BDA-IEO was re-read live on 30 sheets, not all; three Unsplash photos were not checked because of the hourly limit.
- The content of the photos was not judged again, only files, licences and authors.
- Reliability grades are reasoned judgements, not measurements.
- The pages with the licence terms of UC Davis, RSC and the Italian environment ministry refused automated reading.
- The app was tested automatically on the new data, not on a phone.
