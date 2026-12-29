"""Translate the internal (non-user) notes of config and data files from Italian to English (one-off, 2026-12-08).

Covers the `_doc*` / `_note` descriptions of scripts/config/*.json and data/*.json, the source access and licence
notes (sources_registry.json and the NEW_SOURCES of build_source_registry.py, copied into
metadata.official_sources), the catalogue exclusion reasons and CREA notes, and the placeholder note of
data/items_index.json.

Left in Italian on purpose: texts that end up in data_completeness.notes or in Italian user texts
(ethylene/seasonality/calendar notes, HB66 chilling notes, EU variety portal notes, ODC row notes, catalogue
override reasons), the data_completeness.notes kept in merged_items_archive.json, and quotations from sources.

The replacement is textual, so each file keeps its layout and line endings. Every Italian text must be found
at least once (or already be translated), otherwise the script stops. Usage: python scripts/translate_internal_notes.py [--dry-run]
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILES = sorted((ROOT / "scripts" / "config").glob("*.json")) + [
    ROOT / "data" / "draft_legacy_values.json",
    ROOT / "data" / "items_index.json",
    ROOT / "data" / "merged_items_archive.json",
    ROOT / "scripts" / "build_index.py",
    ROOT / "scripts" / "build_source_registry.py",
    ROOT / "scripts" / "fix_corn_sweet.py",
]

T = {
    # --- _doc / _note descriptions -------------------------------------------------------------
    "Calendario dell'orto per gli alimenti aggiunti il 2026-11-05, letto a mano dalle schede di Orto da Coltivare (copie in data/raw/pages/ortodacoltivare.it/). Mesi 1-12. seed = semina in semenzaio; direct = semina diretta; transplant = trapianto o messa a dimora (piante perenni e alberi: impianto); harvest = raccolta. Un valore unico vale per tutte le macro-aree; 'by_area' lo sostituisce per nord/centro/sud_isole quando la scheda distingue i climi. Campi assenti = la scheda non lo dice (restano vuoti). quote = frasi della scheda. Applicato da apply_curated_calendar.py.":
    "Garden calendar for the products added on 2026-11-05, read by hand from the Orto da Coltivare sheets (copies in data/raw/pages/ortodacoltivare.it/). Months 1-12. seed = sowing in a seedbed; direct = direct sowing; transplant = transplanting or planting out (perennials and trees: planting); harvest = harvest. A single value applies to all macro-areas; 'by_area' replaces it for nord/centro/sud_isole when the sheet distinguishes climates. Missing fields = the sheet does not say (left empty). quote = sentences from the sheet. Applied by apply_curated_calendar.py.",
    "Reg. (UE) 1169/2011, Allegato II 'Sostanze o prodotti che provocano allergie o intolleranze' (testo consolidato 01.01.2018, letto su EUR-Lex il 2026-11-05: https://eur-lex.europa.eu/legal-content/IT/TXT/HTML/?uri=CELEX:02011R1169-20180101). Si applicano all'alimento come tale; le castagne non rientrano nella 'frutta a guscio' dell'allegato (elenco chiuso: mandorle, nocciole, noci, anacardi, pecan, noci del Brasile, pistacchi, macadamia).":
    "Reg. (EU) 1169/2011, Annex II 'Sostanze o prodotti che provocano allergie o intolleranze' (consolidated text of 01.01.2018, read on EUR-Lex on 2026-11-05: https://eur-lex.europa.eu/legal-content/IT/TXT/HTML/?uri=CELEX:02011R1169-20180101). They apply to the product as such; chestnuts are not among the annex's 'nuts' (closed list: almonds, hazelnuts, walnuts, cashews, pecans, Brazil nuts, pistachios, macadamia).",
    "Porzioni standard per adulti da IEO SmartFood, 'Porzioni e frequenze' (tabella completa, https://www.smartfood.ieo.it/media/p02bkul0/smartfood-tab-porzioni-e-frequenze-completa.pdf, copia in data/raw/porzioni/), basata sulle porzioni standard LARN-SINU. group -> [grammi, nome IT, nome EN, frequenza IT, frequenza EN].":
    "Standard adult portions from IEO SmartFood, 'Porzioni e frequenze' (full table, https://www.smartfood.ieo.it/media/p02bkul0/smartfood-tab-porzioni-e-frequenze-completa.pdf, copy in data/raw/portions/), based on the LARN-SINU standard portions. group -> [grams, IT name, EN name, IT frequency, EN frequency].",
    "Catalogo curato manualmente (2026-11-04). Mappa ogni alimento alle voci reali delle fonti. crea/bda = codici alimento (crudo/fresco); crea_q/bda_q = 'exact' | 'approx' (approssimazione dichiarata, da segnalare); ucd = slug UC Davis produce-facts-sheets; odc_row = nome riga nelle tabelle PDF Orto da Coltivare; wwf/gp/altro/bs = nome nel calendario WWF / Greenpeace / Altroconsumo / BioSuisse; eufic = chiavi della mappa EUFIC; kw = parole chiave per trovare le schede nelle sitemap (ODC, My-PersonalTrainer). I campi sci/part/cat/it/en sono indicati solo per gli alimenti NUOVI (per quelli della bozza si usano i valori della bozza).":
    "Hand-curated catalogue (2026-11-04). Maps each product to the actual source entries. crea/bda = food codes (raw/fresh); crea_q/bda_q = 'exact' | 'approx' (declared approximation, to be flagged); ucd = UC Davis produce-facts-sheets slug; odc_row = row name in the Orto da Coltivare PDF tables; wwf/gp/altro/bs = name in the WWF / Greenpeace / Altroconsumo / BioSuisse calendar; eufic = EUFIC map keys; kw = keywords to find the sheets in the sitemaps (ODC, My-PersonalTrainer). The sci/part/cat/it/en fields are given only for NEW products (draft products use the draft values).",
    "Revisione sistematica dei candidati esclusi: config/excluded_candidates_review.json e data/excluded_candidates_report.md (make_excluded_report.py).":
    "Systematic review of the excluded candidates: config/excluded_candidates_review.json and data/excluded_candidates_report.md (make_excluded_report.py).",
    "Classi di produzione di etilene corrette sui capitoli di USDA HB66 (2026-11-06). La tabella riassuntiva di HB66 riporta per alcuni frutti il valore a 0 °C, mentre la scala delle classi è a 20 °C: si usa il valore a 20 °C del frutto maturo, cioè quando il frutto è in casa e viene conservato. note = frase aggiunta a compatibility_notes. Applicato da apply_ethylene_curated.py, che ricalcola anche keep_away_from.":
    "Ethylene production classes corrected from the USDA HB66 chapters (2026-11-06). The HB66 summary table gives the 0 °C value for some fruits, while the class scale is at 20 °C: the 20 °C value of the ripe fruit is used, that is when the fruit is at home and being stored. note = sentence added to compatibility_notes. Applied by apply_ethylene_curated.py, which also recomputes keep_away_from.",
    "Mappa Paese EUFIC -> zona climatica (regioni biogeografiche EEA: Alpine=mountain). Ogni Paese è assegnato alla regione PREVALENTE per superficie; 'also' elenca le altre regioni presenti. È un'approssimazione dichiarata: i dati EUFIC sono per Paese, non per zona.":
    "EUFIC country -> climate zone map (EEA biogeographical regions: Alpine=mountain). Each country is assigned to the PREVAILING region by area; 'also' lists the other regions present. It is a declared approximation: EUFIC data are per country, not per zone.",
    "regione anatolica, esclusa dall'aggregazione per zona (resta nei dati per Paese)":
    "Anatolian region, left out of the per-zone aggregation (kept in the per-country data)",
    "Numero di varietà con stato 'Registered' nel registro nazionale ITALIANO, per codice di specie UPOV, dal EU Plant Variety Portal (filtri: Country = Italy, Variety status = Registered), letto il 2026-11-05. Alcune specie risultano con pochi o zero valori perché le varietà sono iscritte sotto un codice affine (es. pesche noci sotto PRUNU_PER, mandarini sotto CITRU_DEL, mirtilli coltivati sotto altri Vaccinium) o perché in Italia la specie ha pochissime varietà registrate.":
    "Number of varieties with status 'Registered' in the ITALIAN national register, per UPOV species code, from the EU Plant Variety Portal (filters: Country = Italy, Variety status = Registered), read on 2026-11-05. Some species show few or zero values because the varieties are listed under a related code (e.g. nectarines under PRUNU_PER, mandarins under CITRU_DEL, cultivated blueberries under other Vaccinium) or because the species has very few registered varieties in Italy.",
    "Varieta' della bozza non trovate nelle fonti testuali, cercate il 2026-11-04 nel Catalogo comune UE / EU Plant Variety Portal (https://ec.europa.eu/food/plant-variety-portal/, ricerca per denominazione 'contains'). Corrispondenza accettata solo se coincide la specie UPOV. status: Registered = iscritta oggi; Surrendered/Expired = iscritta in passato (la varieta' esiste ma oggi non e' piu' nel registro di quel Paese). match: exact = stesso nome; approx = nome registrato leggermente diverso (vedi note). Non cercabili nel portale: erbe aromatiche, funghi, mango, vite (specie non regolamentate o con registro separato).":
    "Draft varieties not found in the text sources, searched on 2026-11-04 in the EU Common Catalogue / EU Plant Variety Portal (https://ec.europa.eu/food/plant-variety-portal/, denomination search 'contains'). A match is accepted only if the UPOV species is the same. status: Registered = listed today; Surrendered/Expired = listed in the past (the variety exists but is no longer in that country's register). match: exact = same name; approx = slightly different registered name (see note). Not searchable in the portal: herbs, mushrooms, mango, grapevine (unregulated species or separate register).",
    "Candidati non inclusi nel database, raccolti in modo sistematico (2026-11-05): voci dei calendari stagionali (WWF, Greenpeace, Altroconsumo, Bio Suisse, EUFIC) non presenti nel database, prodotti ortofrutticoli italiani DOP/IGP su eAmbrosia senza alimento corrispondente, voci della lista esclusi del catalogo. it/en = nome; re = regex per cercare il candidato nelle fonti (IT e EN); eufic = chiavi EUFIC; rel = rilevanza per un'app italiana sulla stagionalità (alta/media/bassa) con motivo; prop = proposta. Le colonne su fonti e schede CREA/BDA sono calcolate da make_excluded_report.py sui dati grezzi già scaricati. comp_re = regex alternativa per le schede di composizione (cercata a inizio voce, per escludere prodotti composti).":
    "Candidates not included in the database, collected systematically (2026-11-05): seasonal calendar entries (WWF, Greenpeace, Altroconsumo, Bio Suisse, EUFIC) missing from the database, Italian PDO/PGI fruit and vegetable products on eAmbrosia with no matching product, entries of the catalogue's excluded list. it/en = name; re = regex to look for the candidate in the sources (IT and EN); eufic = EUFIC keys; rel = relevance for an Italian seasonality app (alta/media/bassa) with the reason; prop = proposal. The source and CREA/BDA columns are computed by make_excluded_report.py on the raw data already downloaded. comp_re = alternative regex for the composition records (matched at the start of the entry, to exclude composite products).",
    "Glossario dell'app (icona '?'). Ogni voce: term, short (una riga, per il tooltip), text (spiegazione breve ma completa), sources (chiavi di metadata.official_sources), see_also, keywords (parole che, trovate nei testi di un alimento, generano il rimando in item.help_refs). Testi scritti per questo progetto sulla base delle fonti indicate. section_links (facoltativo): parole del testo che aprono una sezione della scheda prodotto [{text {it,en}, field}].":
    "App glossary ('?' icon). Each entry: term, short (one line, for the tooltip), text (short but complete explanation), sources (metadata.official_sources keys), see_also, keywords (words that, found in a product's texts, create the link in item.help_refs). Texts written for this project from the listed sources. section_links (optional): words of the text that open a section of the product page [{text {it,en}, field}].",
    "Valori trascritti a mano dai capitoli di USDA ARS Agriculture Handbook 66 (2016) che il parser automatico non aggancia (capitoli multi-prodotto, tabelle di respirazione nei capitoli) o dove la Tab. 1 del PDF contiene refusi (es. Radicchio 8/1310/2311). 'quote' = frase o dati della fonte. Respirazione: classe di Kader a 5 °C; se il capitolo non riporta 5 °C si interpola in modo esponenziale (media geometrica tra 0 e 10 °C), come indicato in 'resp_basis'. Pagine = numerazione del PDF.":
    "Values transcribed by hand from the USDA ARS Agriculture Handbook 66 (2016) chapters that the automatic parser does not catch (multi-product chapters, respiration tables inside chapters) or where Table 1 of the PDF has typos (e.g. Radicchio 8/1310/2311). 'quote' = sentence or data from the source. Respiration: Kader class at 5 °C; if the chapter gives no 5 °C value it is interpolated exponentially (geometric mean between 0 and 10 °C), as stated in 'resp_basis'. Pages = PDF numbering.",
    "Trascrizione di USDA ARS Agriculture Handbook 66 (2016), capitolo 'Chilling and Freezing Injury' (C.Y. Wang): Tab. 1 'Fresh produce susceptible to chilling injury when stored at low but nonfreezing temperatures' (pdf p. 73-74, numerate 63-64) e Tab. 2 'Susceptibility of fresh fruits and vegetables to freezing injury' (pdf p. 75, numerata 65). Testo grezzo: data/raw/usda_hb66.txt righe 7011-7457. match = exact (stesso prodotto) / approx (prodotto affine, dichiarato).":
    "Transcription of USDA ARS Agriculture Handbook 66 (2016), chapter 'Chilling and Freezing Injury' (C.Y. Wang): Table 1 'Fresh produce susceptible to chilling injury when stored at low but nonfreezing temperatures' (pdf p. 73-74, printed 63-64) and Table 2 'Susceptibility of fresh fruits and vegetables to freezing injury' (pdf p. 75, printed 65). Raw text: data/raw/usda_hb66.txt lines 7011-7457. match = exact (same product) / approx (related product, declared).",
    "USDA HB66, 'Table 1. Compatible fresh fruits and vegetables during 7-day storage' (fonte: Thompson et al. 1996), PDF pag. 65-66 (stampate 55-56). Gruppi: 1A = 0-2 °C, 90-98% UR (verdure); 1B = 0-2 °C, 85-95% UR (frutta e meloni); 2 = 7-10 °C, 85-95% UR; 3 = 13-18 °C, 85-95% UR. Nell'area di conservazione l'etilene deve restare sotto 1 ppm; i prodotti sensibili (†) vanno tenuti lontani da quelli che ne producono molto (‡). Il testo estratto dal PDF ha le colonne mescolate: l'assegnazione e' stata ricostruita riga per riga (in ogni riga: prime voci = gruppo 1, ultime = gruppi 2 e 3) e controllata con le temperature ottimali dei capitoli. 'approx' = voce della tabella affine (es. 'Herbs (not basil)', 'Lettuce', 'Endive-chicory').":
    "USDA HB66, 'Table 1. Compatible fresh fruits and vegetables during 7-day storage' (source: Thompson et al. 1996), PDF p. 65-66 (printed 55-56). Groups: 1A = 0-2 °C, 90-98% RH (vegetables); 1B = 0-2 °C, 85-95% RH (fruit and melons); 2 = 7-10 °C, 85-95% RH; 3 = 13-18 °C, 85-95% RH. In the storage area ethylene must stay below 1 ppm; sensitive products (†) must be kept away from heavy producers (‡). The text extracted from the PDF has mixed-up columns: the assignment was rebuilt row by row (in each row: first entries = group 1, last ones = groups 2 and 3) and checked against the optimal temperatures of the chapters. 'approx' = related table entry (e.g. 'Herbs (not basil)', 'Lettuce', 'Endive-chicory').",
    "Scarti e spostamenti decisi a vista sui fogli di anteprima, prima della revisione dell'utente. Numeri = posizione della candidata nel tipo (prima della potatura). Applicati da prune_candidates.py.":
    "Rejections and moves decided by eye on the preview sheets, before the owner's review. Numbers = position of the candidate within the type (before pruning). Applied by prune_candidates.py.",
    "Secondo passaggio (find_image_candidates.py --fill): scarti a vista con i numeri del NOME FILE. Applicati da prune_candidates.py --pass2.":
    "Second pass (find_image_candidates.py --fill): rejections by eye using the FILE NAME numbers. Applied by prune_candidates.py --pass2.",
    "Nomi inglesi alternativi per la ricerca di immagini (find_image_candidates.py, prune_candidates.py) quando il nome del database dà pochi risultati.":
    "Alternative English names for the image search (find_image_candidates.py, prune_candidates.py) when the database name gives few results.",
    "Classificazione visiva delle foto rimaste dopo la revisione dell'utente (2026-11-05). view_type: full_frame (il prodotto riempie l'inquadratura; sarà la principale), isolated_background (sfondo bianco o colorato), plant_in_field (pianta), botanical_plate (tavola botanica), cut_section (tagliato), other (natura morta, mercato, mano...). flags: dish = piatto o ciotola (da sostituire), wrong_item = soggetto sbagliato. variety = varietà o forma particolare ritratta.":
    "Visual classification of the photos left after the owner's review (2026-11-05). view_type: full_frame (the product fills the frame; it will be the main one), isolated_background (white or coloured background), plant_in_field (plant), botanical_plate (botanical plate), cut_section (cut), other (still life, market, hand...). flags: dish = plate or bowl (to be replaced), wrong_item = wrong subject. variety = particular variety or form shown.",
    "Stagionalità italiana per alimenti assenti dai calendari di stagione (aggiunti il 2026-11-05), da fonti specifiche lette a mano. months: mesi (1-12) per stato: S = di stagione, p = inizio (primizie), f = fine stagione; gli altri mesi sono fuori stagione. Le fonti indicano il periodo di raccolta per tutta Italia: lo stesso calendario è applicato alle tre macro-aree. quote = frase della fonte. derive = stagionalità copiata da un altro alimento della stessa specie (derivazione dichiarata). Applicato da apply_curated_seasonality.py.":
    "Italian seasonality for products missing from the seasonal calendars (added on 2026-11-05), from specific sources read by hand. months: months (1-12) per state: S = in season, p = start (early produce), f = end of season; the other months are out of season. The sources give the harvest period for the whole of Italy: the same calendar is applied to the three macro-areas. quote = sentence from the source. derive = seasonality copied from another product of the same species (declared derivation). Applied by apply_curated_seasonality.py.",
    "USDA Agriculture Handbook 66 (2016), capitolo 'Respiratory Metabolism', Table 1 'Respiration rates of various perishable commodities' (classificazione di Kader, mg CO2/kg/h a 5 °C), PDF pag. 78 (pag. stampata 68). Classi: very_low <5, low 5-10, moderate 10-20, high 20-40, very_high 40-60, extremely_high >60. 'approx' = alimento non citato ma rientrante nella voce (es. 'citrus', 'nuts', 'lettuce', 'pepper', 'mushroom').":
    "USDA Agriculture Handbook 66 (2016), chapter 'Respiratory Metabolism', Table 1 'Respiration rates of various perishable commodities' (Kader classification, mg CO2/kg/h at 5 °C), PDF p. 78 (printed p. 68). Classes: very_low <5, low 5-10, moderate 10-20, high 20-40, very_high 40-60, extremely_high >60. 'approx' = product not named but covered by the entry (e.g. 'citrus', 'nuts', 'lettuce', 'pepper', 'mushroom').",
    "Stima per prodotti sensibili al freddo misurati solo a temperature >= 10 °C: il tasso viene riportato a 5 °C con i Q10 tipici di USDA HB66 'Respiratory Metabolism' (0-10 °C: 2,5-4,0; 10-20 °C: 2,0-2,5; PDF p. 78), usando il valore minimo di ogni fascia, cioè la stima più prudente (tasso più alto). Classe marcata come stimata.":
    "Estimate for chilling-sensitive products measured only at temperatures >= 10 °C: the rate is brought to 5 °C with the typical Q10 values of USDA HB66 'Respiratory Metabolism' (0-10 °C: 2.5-4.0; 10-20 °C: 2.0-2.5; PDF p. 78), using the lowest value of each range, that is the most cautious estimate (highest rate). The class is marked as estimated.",
    "Profondità di semina (cm) e sesto d'impianto (cm tra le file x cm tra le piante) trascritti a mano dalla tabella local_sources/odc-tabella-nord.pdf (2026-11-04). Nel PDF il testo è convertito in curve. extract_local_pdfs.py verifica che le stesse celle siano graficamente identiche nelle tabelle Centro e Sud. Controllo visivo 2026-11-04 delle righe segnalate come diverse: valori uguali tranne Arachidi (Sud 40x25).":
    "Sowing depth (cm) and plant spacing (cm between rows x cm between plants) transcribed by hand from the table local_sources/odc-tabella-nord.pdf (2026-11-04). In the PDF the text is converted to outlines. extract_local_pdfs.py checks that the same cells are graphically identical in the Centro and Sud tables. Visual check on 2026-11-04 of the rows flagged as different: same values except Arachidi (Sud 40x25).",
    "Parole chiave (regex, a inizio parola) per collegare i PAT vegetali MASAF agli alimenti. include = radici del nome italiano e nomi locali; exclude = falsi positivi. Il mais dolce usa solo 'mais dolce' (i PAT di mais sono quasi tutti da farina/polenta).":
    "Keywords (regex, at the start of a word) to link the MASAF plant PATs to the products. include = roots of the Italian name and local names; exclude = false positives. Sweet corn uses only 'mais dolce' (the corn PATs are almost all for flour/polenta).",
    "Verifica dei valori della bozza rimasti 'da verificare' (2026-12-07), da fonti lette a mano. Applicato da apply_pending_verification.py. calendar: mesi 1-12; national = vale per tutte e tre le macro-aree; by_area = sostituisce il valore nazionale per la sola chiave indicata in quella macro-area; una chiave assente resta vuota (lacuna). seed = semina in semenzaio, direct = semina in campo, transplant = trapianto o messa a dimora, harvest = raccolta. agronomic: distanze in cm (righe x piante, come il riquadro di Orto da Coltivare); per gli intervalli il campo numerico riporta il valore minimo e la nota riporta l'intervallo; sun = punteggio 1-5 di Orto da Coltivare. Ogni dato ha la sua fonte (sources) e la citazione (quotes, solo nelle note interne in italiano). Copie delle fonti in data/raw/pages/ortodacoltivare.it/ (schede del 2026-11-04) e data/raw/pending_sources/.":
    "Verification of the draft values still 'to be verified' (2026-12-07), from sources read by hand. Applied by apply_pending_verification.py. calendar: months 1-12; national = applies to all three macro-areas; by_area = replaces the national value for the given key only, in that macro-area; a missing key stays empty (gap). seed = sowing in a seedbed, direct = sowing in the field, transplant = transplanting or planting out, harvest = harvest. agronomic: distances in cm (rows x plants, as in the Orto da Coltivare box); for ranges the numeric field holds the lowest value and the note gives the range; sun = Orto da Coltivare 1-5 score. Each value has its source (sources) and quotation (quotes, only in the Italian internal notes). Copies of the sources in data/raw/pages/ortodacoltivare.it/ (sheets of 2026-11-04) and data/raw/pending_sources/.",
    "Corrispondenze per enrich_polyphenols.py. usda_ndb_fallback: codice NDB della USDA Flavonoid Database 3.3 quando il codice FDC dell'alimento (enrich_bioactives.FDC) non e' presente nella banca dati dei flavonoidi ('approx' = voce simile). phenol_explorer: nome dell'alimento in Phenol-Explorer 3.6 (solo crudo/fresco; 'approx' = voce simile).":
    "Matches for enrich_polyphenols.py. usda_ndb_fallback: USDA Flavonoid Database 3.3 NDB code when the product's FDC code (enrich_bioactives.FDC) is not in the flavonoid database ('approx' = similar entry). phenol_explorer: product name in Phenol-Explorer 3.6 (raw/fresh only; 'approx' = similar entry).",
    "Correzioni manuali verificate sul testo della fonte, applicate da enrich_postharvest.py dopo l'estrazione automatica.":
    "Manual corrections checked against the source text, applied by enrich_postharvest.py after the automatic extraction.",
    "Corrispondenze con SU-EATABLE LIFE (Petersson et al. 2021, Sci Data 8:127; CC BY 4.0). Per ogni alimento: [voce carbonio, voce acqua, corrispondenza]. 'item:NOME' = voce del foglio 'for users'; 'typ:NOME' = valore della tipologia; null = nessuna voce adatta. Voci di pieno campo (openfield) per i prodotti di stagione; '(I)' = importato (frutti tropicali). greenhouse: voce in serra riscaldata '(G)' o non riscaldata '(g)' da mostrare come confronto 'fuori stagione'.":
    "Matches with SU-EATABLE LIFE (Petersson et al. 2021, Sci Data 8:127; CC BY 4.0). For each product: [carbon entry, water entry, match]. 'item:NAME' = entry of the 'for users' sheet; 'typ:NAME' = typology value; null = no suitable entry. Open-field entries for seasonal products; '(I)' = imported (tropical fruit). greenhouse: heated '(G)' or unheated '(g)' greenhouse entry to show as the 'out of season' comparison.",
    "Registro delle fonti (copiato in metadata.official_sources). Numerazione = prompt Fase 1; 'agg.' = fonti aggiunte in accordo con l'utente.":
    "Source register (copied into metadata.official_sources). Numbering = Phase 1 prompt; 'agg.' = sources added in agreement with the owner.",
    "Casi generali in cui le fonti danno valori diversi: perché accade, come si è deciso, perché. Bilingue, in metadata.source_conflicts.":
    "General cases where the sources give different values: why it happens, what was decided and why. Bilingual, in metadata.source_conflicts.",
    "Descrizione delle fonti per metadata.official_sources: what (cos'è), authority (perché è autorevole), offers (cosa offre al database). Bilingue. Gli alimenti e le voci per cui ogni fonte è stata consultata sono calcolati da build_source_registry.py.":
    "Source descriptions for metadata.official_sources: what (what it is), authority (why it is authoritative), offers (what it gives the database). Bilingual. The products and fields each source was consulted for are computed by build_source_registry.py.",
    "Presentazione delle fonti nell'app (riquadro come in 'Fonti e Link Utili': logo, titolo in grassetto, editore in grigio). publisher = {it, en} ente o atto, breve; title = titolo del documento senza l'editore. logo_alias = logo di un'altra fonte dello stesso ente, usato se la fonte non ha un logo suo. Revisione 2026-11-13. logo_search = testo da cercare per trovare il logo (Admin Studio, scheda Loghi).":
    "How the sources are shown in the app (box as in 'Fonti e Link Utili': logo, title in bold, publisher in grey). publisher = {it, en} body or act, short; title = document title without the publisher. logo_alias = logo of another source from the same body, used when the source has no logo of its own. Reviewed on 2026-11-13. logo_search = text to search for to find the logo (Admin Studio, Logos tab).",
    "Trascrizione della tabella 'Storing Fresh Fruits and Vegetables for Better Taste' (A. Kader, J. Thompson, K. Sylva, L. Harris - UC Davis Postharvest Technology Center / UC ANR Publication 21590), PDF https://ucanr.edu/sites/default/files/2011-07/115275.pdf (copia in data/raw/ucdavis_storing/115275.pdf). Gruppi: refrigerator, ripen_on_counter_then_refrigerator, room_temperature_only. 'approx' = voce della tabella simile (es. 'leafy vegetables', 'herbs (not basil)', 'peppers' per il peperoncino). Note della tabella: (*) aglio, cipolle secche, patate e patate dolci in dispensa ben ventilata, patate al buio; (+) cetrioli, melanzane e peperoni possono stare in frigo 1-3 giorni se usati subito dopo; mele: frigo se piu' di 7 giorni, ambiente se meno di 7 giorni.":
    "Transcription of the table 'Storing Fresh Fruits and Vegetables for Better Taste' (A. Kader, J. Thompson, K. Sylva, L. Harris - UC Davis Postharvest Technology Center / UC ANR Publication 21590), PDF https://ucanr.edu/sites/default/files/2011-07/115275.pdf (copy in data/raw/ucdavis_storing/115275.pdf). Groups: refrigerator, ripen_on_counter_then_refrigerator, room_temperature_only. 'approx' = similar table entry (e.g. 'leafy vegetables', 'herbs (not basil)', 'peppers' for chilli pepper). Table notes: (*) garlic, dry onions, potatoes and sweet potatoes in a well-ventilated pantry, potatoes in the dark; (+) cucumbers, aubergines and peppers can stay in the fridge 1-3 days if used soon after; apples: fridge if more than 7 days, room temperature if less than 7 days.",
    "Codice di specie UPOV (UPOV code) usato dal Catalogo comune UE / EU Plant Variety Portal (lista 'UPOV species' del portale, letta il 2026-11-05). register: VEG = specie ortive (Dir. 2002/55/CE), AGR = specie agricole (Dir. 2002/53/CE), FRU = specie da frutto (Dir. 2008/90/CE). null = specie non regolamentata nel catalogo UE (erbe aromatiche, funghi, frutti tropicali, vite, ecc.). 'approx' = gruppo/specie piu' vicina.":
    "UPOV species code used by the EU Common Catalogue / EU Plant Variety Portal (the portal's 'UPOV species' list, read on 2026-11-05). register: VEG = vegetable species (Dir. 2002/55/EC), AGR = agricultural species (Dir. 2002/53/EC), FRU = fruit species (Dir. 2008/90/EC). null = species not regulated in the EU catalogue (herbs, mushrooms, tropical fruit, grapevine, etc.). 'approx' = nearest group/species.",
    "Valori della bozza originale (v1.0.0, 2026-11-02) non riportati in database.json, con il motivo nelle note di ciascun alimento. La bozza completa è in data/_backup_bozza_2026-11-04/.":
    "Values of the original draft (v1.0.0, 2026-11-02) not carried into database.json; the reason is in each product's notes. The full draft is in data/_backup_bozza_2026-11-04/.",
    "Varieta' verificate (Slow Food, Orto da Coltivare) ma di mais da granella/polenta, non di mais dolce: la scheda descrive la pannocchia fresca (decisione utente 2026-11-04).":
    "Varieties verified (Slow Food, Orto da Coltivare) but of grain/polenta corn, not sweet corn: the product page describes the fresh cob (owner's decision of 2026-11-04).",
    "Schede unite ad altre (merge_items.py), conservate integre.":
    "Product records merged into others (merge_items.py), kept whole.",
    # --- catalogue exclusion reasons and CREA notes (internal, items_index only) ------------------
    "nessuna scheda di composizione in CREA né BDA-IEO": "no composition record in CREA or BDA-IEO",
    "nessuna voce CREA/BDA specifica (solo 'cicoria di campo')": "no specific CREA/BDA entry (only 'cicoria di campo')",
    "nessuna voce CREA/BDA specifica": "no specific CREA/BDA entry",
    "una sola fonte stagionale/conservazione": "only one seasonality/storage source",
    "una sola fonte stagionale": "only one seasonality source",
    "non si consumano fresche (solo trasformate)": "not eaten fresh (processed only)",
    "nessuna scheda di composizione CREA; calendario solo svizzero/europeo": "no CREA composition record; Swiss/European calendar only",
    "CREA ha solo 006596 'Topinambur, cotto, bollito' (non crudo)": "CREA has only 006596 'Topinambur, cotto, bollito' (not raw)",
    "CREA ha solo 008500 'Arachidi, tostate'": "CREA has only 008500 'Arachidi, tostate'",
    "CREA ha solo 'Mais, dolce, in scatola, sgocciolato' (000070), non usato: prodotto salato e trattato; nutrizione da BDA-IEO 50086 'MAIS DOLCE, crudo'":
    "CREA has only 'Mais, dolce, in scatola, sgocciolato' (000070), not used: salted, processed product; nutrition from BDA-IEO 50086 'MAIS DOLCE, crudo'",
    "CREA ha 'Fiocchi d'avena', non la granella": "CREA has 'Fiocchi d'avena', not the grain",
    "voce da individuare nel PDF al Passo 1.3": "entry to be found in the PDF at Step 1.3",
    # --- source access and licence notes (metadata.official_sources, monolingual) --------------
    "API interna POST /api/BDA/FoodComponents": "internal API POST /api/BDA/FoodComponents",
    "Vedi condizioni d'uso: https://bda.ieo.it/?page_id=146": "See the terms of use: https://bda.ieo.it/?page_id=146",
    "HTML statico": "static HTML",
    "Testi protetti: usati solo come fonte di fatti, rielaborati": "Protected texts: used only as a source of facts, rewritten",
    "testo normativo": "legal text",
    "HTML, una scheda per alimento": "HTML, one page per product",
    "solo browser (Cloudflare)": "browser only (Cloudflare)",
    "Pubblicazione governativa USA": "US government publication",
    "Dati rielaborati graficamente nell'app (decisione utente)": "Data redrawn graphically in the app (owner's decision)",
    "HTML per filiera": "HTML per supply chain",
    "dati: https://www.eufic.org/en/global/ajax-map": "data: https://www.eufic.org/en/global/ajax-map",
    "API v2 (token in .env)": "API v2 (token in .env)",
    "API pubblica POST /eambrosia-public-api/api/gi-applications/filter (scripts/fetch_eambrosia.py)":
    "public API POST /eambrosia-public-api/api/gi-applications/filter (scripts/fetch_eambrosia.py)",
    "Solo PD, CC0, CC BY, CC BY-SA": "PD, CC0, CC BY, CC BY-SA only",
    "Pubblico dominio (governo USA)": "Public domain (US government)",
    "Pubblico dominio": "Public domain",
    "Escluse licenze NC": "NC licences excluded",
    "CSV ufficiale + API (fonte non italiana, usata solo dove mancano CREA/BDA o per i carotenoidi)":
    "official CSV + API (non-Italian source, used only where CREA/BDA are missing or for carotenoids)",
    "Dominio pubblico USA (CC0)": "US public domain (CC0)",
    "Dominio pubblico USA": "US public domain",
    "JSON https://www.fsis.usda.gov/shared/data/EN/foodkeeper.json letto col browser":
    "JSON https://www.fsis.usda.gov/shared/data/EN/foodkeeper.json read with the browser",
    "sitemap XML dei Presìdi e dell'Arca del Gusto": "XML sitemaps of the Presidia and the Ark of Taste",
    "API (licenza Unsplash)": "API (Unsplash licence)",
    "database Access Flav_R03-3.accdb esportato in CSV": "Access database Flav_R03-3.accdb exported to CSV",
    "composition-data.xlsx (download ufficiale)": "composition-data.xlsx (official download)",
    "Gratuito; uso commerciale solo con permesso degli autori e citazione (Rothwell et al., Database 2013)":
    "Free; commercial use only with the authors' permission and citation (Rothwell et al., Database 2013)",
    "ricerca per denominazione dal browser (POST del modulo)": "denomination search from the browser (form POST)",
    "Commissione europea, riuso consentito con citazione": "European Commission, reuse allowed with citation",
    "PDF (copia in data/raw/portions/)": "PDF (copy in data/raw/portions/)",
    "tabella xlsx per Regione e categoria": "xlsx table by region and category",
    "CSV ufficiale (data.ademe.fr)": "official CSV (data.ademe.fr)",
    "pagina web letta dal browser": "web page read with the browser",
    "PDF (copia in data/raw/ucdavis_storing/)": "PDF (copy in data/raw/ucdavis_storing/)",
    "Normattiva (copia in data/raw/national_calendars/)": "Normattiva (copy in data/raw/national_calendars/)",
    "Testo normativo pubblico": "Public legal text",
    "pagina web (copia in data/raw/national_calendars/)": "web page (copy in data/raw/national_calendars/)",
    "PDF (copia in data/raw/seasonality_sources/)": "PDF (copy in data/raw/seasonality_sources/)",
    "Atto pubblico UE": "Public EU act",
    "Atto pubblico": "Public act",
    "pagina web letta col browser (estratto in data/raw/seasonality_sources/)": "web page read with the browser (extract in data/raw/seasonality_sources/)",
    "servizio ArcGIS EEA, strato semplificato in data/raw/eea_biogeo/ (scripts/build_europe_map.py)":
    "EEA ArcGIS service, simplified layer in data/raw/eea_biogeo/ (scripts/build_europe_map.py)",
    "pagina web (report FAO)": "web page (FAO report)",
    "articolo scientifico (DOI)": "scientific article (DOI)",
    "PDF ufficiale USDA": "official USDA PDF",
    "file ASCII ufficiale sr28asc.zip, tabella FOOD_DES (copia in data/raw/usda_sr28/)": "official ASCII file sr28asc.zip, FOOD_DES table (copy in data/raw/usda_sr28/)",
    "PDF ufficiale (copia in data/raw/pending_sources/), letto a mano": "official PDF (copy in data/raw/pending_sources/), read by hand",
    "Atto amministrativo regionale (L. 633/1941, art. 5)": "Regional administrative act (L. 633/1941, art. 5)",
    "PDF ufficiali per coltura (copia in data/raw/pending_sources/), letti a mano": "official PDFs per crop (copy in data/raw/pending_sources/), read by hand",
    "PDF dei disciplinari dall'API pubblica eAmbrosia (copia in data/raw/pending_sources/gi/), letti a mano":
    "PDFs of the specifications from the eAmbrosia public API (copy in data/raw/pending_sources/gi/), read by hand",
    "Atti ufficiali UE": "Official EU acts",
}


def forms(s):
    """Encodings a string can have in the files: JSON with or without ASCII escapes (Python literals match the first)."""
    return {json.dumps(s, ensure_ascii=False)[1:-1], json.dumps(s)[1:-1]}


def main():
    dry = "--dry-run" in sys.argv
    # Longer texts first, so that a short text inside a longer one is not replaced first
    order = sorted(T, key=len, reverse=True)
    texts = {f: f.read_bytes().decode("utf-8") for f in FILES}
    new = dict(texts)
    missing = []
    for it in order:
        hits = 0
        for f in FILES:
            for enc in forms(it):
                quoted = f'"{enc}"'
                n = new[f].count(quoted)
                if n:
                    hits += n
                    en = json.dumps(T[it], ensure_ascii=False)[1:-1]
                    new[f] = new[f].replace(quoted, f'"{en}"')
        if not hits and not any(f'"{json.dumps(T[it], ensure_ascii=False)[1:-1]}"' in new[f] for f in FILES):
            missing.append(it[:80])
    if missing:
        sys.exit("Not found:\n- " + "\n- ".join(missing))
    for f in FILES:
        if new[f] != texts[f]:
            print(("would update" if dry else "updated"), f.relative_to(ROOT))
            if not dry:
                f.write_bytes(new[f].encode("utf-8"))


if __name__ == "__main__":
    main()
