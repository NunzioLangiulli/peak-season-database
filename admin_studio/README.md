# Peak Season Admin Studio

A browser dashboard to edit the app's texts, images and icons and to build the app, without writing code.

The Studio interface is in English. App texts are always entered in both Italian and English (fields "Italian (app text)" and "English (app text)").

Every button has a small **?** next to it: hover over it to read what the button does and does not do, or click it to keep the explanation open.

## Starting it

- **Windows:** double-click `Start_Admin_Studio.bat`.
- **Mac/Linux:** `./Start_Admin_Studio.sh`.

The browser opens at http://localhost:8765. If that port is busy (for example because of the app's web preview), the Studio uses the next free port and prints the address in the console window. To stop the Studio, close the console window.

## Minimum requirements

- **Python 3.10 or later**, on the PATH as `python` or `py`.
- **Python modules**, installed once with:
  ```
  python -m pip install -r admin_studio/requirements.txt
  ```
  The modules are Pillow, jsonschema and requests. The web server uses only the standard library: Flask is not needed.
- **To build the APK:**
  - Flutter. The Studio looks for it in the `FLUTTER` variable, then on the PATH, then in `C:\src\flutter\bin\flutter.bat`.
  - Android SDK, with licences accepted once with `flutter doctor --android-licenses`.
  - The app repository ([peak-season-app](https://github.com/NunzioLangiulli/peak-season-app)) cloned into the `app/` folder of this repository.
- **For the Icons and Images tabs:** an internet connection, needed for Material icons and to download photos.

## Tabs

| Tab | What it edits | Files |
|---|---|---|
| App Copy | interface texts, in Italian and English; keys cannot be changed | `data/ui_copy.json` |
| Shared Corpus | texts shared by several products; a change applies to every linked product | `data/database.json` |
| Product Texts | the texts of each product: specific text, or a corpus entry with an optional addition | `data/database.json` |
| Images | main photo (star), view type, search for new photos, download from URL and delete photos (🗑; the original is backed up first) | `assets/images/`, `_metadata.json`, `_primary_manual.json`, database |
| Icons | the icon of every state, category, zone and interface element | `data/ui_config.json` (and the database for `database` entries) |
| Logos | each source's logo (uploaded from your computer), publisher and title shown in the source boxes, search text to find the logo; at the top, the list of missing logos, ready to copy | `app/assets/sources/`, `local_sources/source_logos/`, `scripts/config/source_display.json`, database |
| Links | every link: general ones (the sources) and per product, which you can edit, add or delete | `scripts/config/link_overrides.json`, database |
| Help Texts | the "?" explanations of the app (glossary), with where each one is used in the app; lists start with "• " | `scripts/config/glossary.json`, database (via `scripts/build_help.py`) |
| READMEs | the README files published on GitHub, grouped by repository (database / app), with Code / Preview / Both views | `README.md`, `scripts/README.md`, `admin_studio/README.md`, `app/README.md` |

**Save Changes** saves the changes in the open tab and does three things:
1. before writing, it stores a backup copy in `data/_snapshots/_studio_backup_*`;
2. it checks the database with `scripts/validate_db.py`;
3. it updates the app files in `app/assets` with `scripts/build_app_assets.py`.

If the check finds errors, the files are restored to their previous state.

Texts can also be exported to CSV and re-imported (`;` separator, opens in Excel).

The ☾/☀ button in the header switches between light and dark theme; by default the Studio follows the system setting and remembers your choice.

## Downloading a photo

1. In the Images tab, choose the product.
2. Use the quick links (Wikimedia Commons by scientific and English name, USDA ARS) to find a photo.
3. Paste the address of the page or of the photo and press **Download and Add to Gallery**.

Author, licence and source page are filled in automatically in two cases:
- **Wikimedia Commons:** taken from the Commons API.
- **USDA ARS:** photos are in the public domain; the author comes from the "Photo by" caption.

For other sources, enter author and licence in the form: without them the photo is not added to the gallery. The photo is saved as `<id>_NN.jpg` (at most 2400 px) and converted to WebP for the app.

## Source logos

1. At the top of the Logos tab is the list of missing logos: press **Copy List** and search for the images line by line. Each source also has a **Search Images** button.
2. Save the image on your computer, preferably a large PNG with a transparent background.
3. Press **Upload Logo** on the right source.

The Studio removes a uniform light background and scales the logo to 128 px. If the logo is dark, it is flagged so that it gets lightened in the app's dark theme. The original is kept in `local_sources/source_logos/`.

Changes to product links are kept even when the links are regenerated by the scripts.

## Versions & Git

The right-hand panel shows, for the app and for the database:
- the current version;
- whether it is already released on GitHub, or is newer than the last release;
- how many files are not committed and how many commits are not pushed;
- the last commit.

The **New version** buttons (patch / minor / major, or a custom x.y.z) write the version everywhere it lives:
- **app:** `app/lib/app_info.dart`, `app/pubspec.yaml` (the build number goes up by 1) and the app README;
- **database:** `DB_VERSION` and `DB_RELEASE_DATE` in `scripts/build_app_support_metadata.py`, then the metadata is rebuilt and validated.

Nothing is published at that point.

**Commit & Push…** shows the changed files, asks for an English commit message and then:
1. syncs the data into the app;
2. validates the database;
3. commits and pushes both repositories.

It builds no APK and creates no release.

## Two repositories, two messages

The database (project root) and the app (`app/`) are two separate GitHub repositories.

Both **Publish…** and **Commit & Push…** show one box per repository, with:
- a checkbox to include it;
- its changed files;
- its own commit message, already proposed in the project style.

The project style is: English, one line, verb first, an optional `Area:` prefix, no full stop. Examples: `Admin Studio: add READMEs tab`, or `Peak Season 1.2.0` / `Database 1.2.0` for a new version.

How the two repositories behave on their own:
- **One repository without changes** is skipped.
- **Unticked repository:** it stays as it is.
- **Separate versions:** the app can get new versions while the database stays on the same one, and vice versa.
- **Releases:** a release is created only for an included repository whose version has none yet.
- **APK:** the tests and the APK build run only when the app is included.

## Publishing

**Publish…** (right-hand panel) first shows a summary: changed files in both repositories, database and app versions, and whether new GitHub releases will be created. After you confirm, `admin_studio/publish.py` runs, stopping at the first failure:
1. sync the data into the app;
2. validate the database;
3. run the app tests;
4. build the Android APK;
5. commit both repositories with your message (English, no co-author lines);
6. push them;
7. create the missing releases: database `v<DB_VERSION>`, and app `v<pubspec version>` with the APK attached.

A release is created only for a version that has none yet, so raise the version first: `DB_VERSION` in `scripts/build_app_support_metadata.py` for the database, `version` in `app/pubspec.yaml` for the app.

## iPhone

An iPhone app can only be compiled on a Mac. Here GitHub Actions (`app/.github/workflows/ios.yml`) builds an **unsigned .ipa** on a cloud Mac:
- **automatically**, whenever an app release is published, for example with **Publish…**;
- **by hand**, from *Actions → iOS build → Run workflow* on github.com.

You sign and install the .ipa with your own free Apple ID using Sideloadly or AltStore/SideStore; with a free Apple ID it must be re-signed every 7 days. App Store or TestFlight would need a paid Apple Developer account. The panel's **Build for iPhone** section repeats these steps.

## Build & Deploy

The right-hand panel shows whether database, texts, icons, photos and APK are in sync with the app.

- **Sync App** updates the app files.
- **Build Android APK** syncs the files, runs `flutter build apk --release` with a live log and at the end opens `build/app/outputs/flutter-apk/`.

To see changes in an app running with `flutter run`, press capital **R** in the Flutter terminal (Hot Restart). Lowercase `r` is not enough, because JSON files are read only at startup.

## Folder contents

- `studio.py`: server and API. It accepts requests only from this computer (127.0.0.1) and can run only the expected commands.
- `images.py`: gallery and downloads.
- `sources.py`: source logos, publishers and titles; general and per-product links.
- `helptexts.py`: help texts and where they are used.
- `publish.py`: one-click publishing (also runs from the command line: `--preview`, `--message`).
- `icons.py`: icon map.
- `static/`: the page (`buttonhelp.js` = the "?" next to the buttons, `index.html`, `studio.css`, `core.js`, `copy.js`, `images.js`, `icons.js`, `sources.js`, `helptexts.js`, `readmes.js`, `build.js`).
- `requirements.txt`, `Start_Admin_Studio.bat`, `Start_Admin_Studio.sh`.
