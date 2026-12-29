"""Phase 2 - PNG previews of the app screens (without a phone).

Uses the web build of the *real* app (same Flutter code as Android/iOS) and
screenshots it with Playwright + Microsoft Edge at phone size.
Long pages (product page, settings) are captured with a
"very tall phone", so the whole page is visible as if scrolled.

Notifications do not exist in the browser: for those a graphic
Android simulation is generated with the real texts computed by the app
(exported by app/test/preview_export_test.dart).

Prerequisites (once):
    pip install playwright
    cd C:\\dev\\peak_season && flutter build web --release --no-web-resources-cdn
    (in another terminal) python -m http.server 8765 --bind 127.0.0.1 -d C:\\dev\\peak_season\\build\\web
    cd C:\\dev\\peak_season && set PREVIEW_EXPORT=1 && flutter test test/preview_export_test.dart

Usage:  python scripts/preview_screens.py [screen_name ...]
Output: ui_previews/phase2/v2/*.png
"""
import os
import html
import json
import re
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "ui_previews" / "phase2" / "v2"
# PREVIEW_PORT overrides the port (8765 may be taken by the Admin Studio)
URL = f"http://127.0.0.1:{os.environ.get('PREVIEW_PORT', '8765')}/"
W, H = 390, 844  # iPhone 14 / Pixel 7 circa, in punti logici
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
NOTIF_JSON = ROOT.parent / "app" / "build" / "notification_preview.json"

# Starting state: a few favourites and something on the list, to see the active icons.
BASE_PREFS = {
    "onboardingSeen": True,  # welcome tour already seen (its pages have their own shots)
    "favoriteIds": ["cavolo_nero_black_kale", "cachi_persimmon", "mela_apple"],
    "shoppingListIds": ["mela_apple", "zucca_pumpkin", "finocchio_fennel", "porro_leek", "pomodoro_tomato"],
    "dislikedIds": [],
    "inCartIds": ["finocchio_fennel"],
}


def prefs_script(prefs: dict) -> str:
    # shared_preferences_web salva in localStorage "flutter.<chiave>" = JSON
    lines = ["localStorage.clear();"]
    for k, v in prefs.items():
        lines.append(f"localStorage.setItem({json.dumps('flutter.' + k)}, {json.dumps(json.dumps(v))});")
    return "\n".join(lines)


def shot(browser, name, prefs=None, actions=(), dark=False, query="", height=H, wait_ms=4000):
    ctx = browser.new_context(
        viewport={"width": W, "height": height},
        device_scale_factor=2,
        color_scheme="dark" if dark else "light",
    )
    ctx.add_init_script(prefs_script({**BASE_PREFS, **(prefs or {})}))
    page = ctx.new_page()
    page.goto(URL + (f"?{query}" if query else ""))
    page.wait_for_selector("flutter-view", timeout=60000)
    page.wait_for_timeout(wait_ms)
    for a in actions:
        kind, *args = a
        if kind == "click":
            page.mouse.click(*args)
        elif kind == "wait":
            page.wait_for_timeout(args[0])
        elif kind == "scroll":
            page.mouse.move(W / 2, H / 2)
            page.mouse.wheel(0, args[0])
    page.wait_for_timeout(1500)
    path = OUT / f"{name}.png"
    page.screenshot(path=str(path))
    ctx.close()
    print("ok", path.name)


# --- Android notification simulation ------------------------------------------

def _line(s: str) -> str:
    # lines use <b> as in Android (htmlFormatLines); the rest is escaped
    parts = re.split(r"(</?b>)", s)
    return "".join(p if p in ("<b>", "</b>") else html.escape(p) for p in parts)


def _notif(n, expanded=True, close=None, app="Peak Season", when=""):
    title = f"<div class='t'>{html.escape(n['title'])}</div>" if n.get("title") else ""
    lines = "".join(f"<div class='l'>{_line(x)}</div>" for x in n.get("lines", [])) if expanded else ""
    body = "" if expanded and n.get("lines") else f"<div class='b'>{html.escape(n['body'])}</div>"
    action = f"<div class='act'>{html.escape(close)}</div>" if close else ""
    return f"""<div class='n'>
      <div class='h'><span class='ic'>{LEAF}</span>{app}{(' · ' + when) if when else ''}<span class='chev'>⌃</span></div>
      {title}{body}{lines}{action}</div>"""


LEAF = ("<svg viewBox='0 0 24 24' width='14' height='14' fill='#2E7D32'><rect x='5' y='20.5' width='14' height='2' rx='1'/>"
        "<rect x='11' y='5' width='2' height='16' rx='1'/><path d='M12 18.5C7 18.5 3.5 15.5 3.5 11C8.5 11 12 14 12 18.5Z'/>"
        "<path d='M12 15C17 15 20.5 12 20.5 7.5C15.5 7.5 12 10.5 12 15Z'/><path d='M12 9.5C9.5 8 9 4.8 12 1.5C15 4.8 14.5 8 12 9.5Z'/></svg>")

CSS = """
body{margin:0;font-family:Roboto,'Segoe UI',sans-serif;width:390px}
.scr{width:390px;height:844px;position:relative;overflow:hidden;color:#fff}
.lock{background:linear-gradient(170deg,#3e5b46,#1d2b22 60%,#101712)}
.shade{background:#1c1f1c}
.clock{text-align:center;font-size:76px;font-weight:300;margin-top:70px;letter-spacing:-2px}
.date{text-align:center;font-size:15px;opacity:.85;margin-top:-4px}
.list{position:absolute;left:12px;right:12px;top:230px}
.shade .list{top:150px}
.n{background:rgba(245,247,242,.96);color:#1b1f1b;border-radius:24px;padding:14px 16px 14px;margin-bottom:8px}
.h{font-size:12px;color:#4a4f4a;display:flex;align-items:center;gap:6px}
.chev{margin-left:auto;font-size:12px;color:#777}
.t{font-weight:700;font-size:15px;margin-top:6px}
.b{font-size:13.5px;color:#3c403c;margin-top:2px}
.l{font-size:13px;color:#2f332f;margin-top:4px;line-height:1.3}
.act{display:inline-block;margin-top:10px;font-weight:700;color:#2E7D32;font-size:14px;padding:6px 14px;border-radius:16px;background:#E3EEDC}
.qs{display:flex;gap:10px;padding:52px 16px 0}
.qs div{flex:1;height:56px;border-radius:28px;background:#2b302b}
.qs div.on{background:#A5D6A7}
.top{position:absolute;top:10px;left:20px;right:20px;font-size:13px;display:flex;justify-content:space-between;opacity:.9}
.cap{position:absolute;bottom:14px;left:0;right:0;text-align:center;font-size:11px;opacity:.7}
.shade .cap{color:#ccc}
"""


def render_notifications(browser):
    if not NOTIF_JSON.exists():
        print("missing", NOTIF_JSON, "(run the export test, see the docstring)")
        return
    d = json.loads(NOTIF_JSON.read_text(encoding="utf-8"))
    cap = "Simulazione grafica Android · testi reali generati dall'app"
    pages = {
        "20_notification_lock_list_highlighted": f"""
          <div class='scr lock'><div class='top'><span>Iliad</span><span>🔋 82%</span></div>
          <div class='clock'>17:42</div><div class='date'>venerdì 6 novembre</div>
          <div class='list'>{_notif(d['highlight'], close=d['close'])}</div><div class='cap'>{cap}</div></div>""",
        "21_notification_list_only": f"""
          <div class='scr lock'><div class='top'><span>Iliad</span><span>🔋 82%</span></div>
          <div class='clock'>17:42</div><div class='date'>venerdì 6 novembre</div>
          <div class='list'>{_notif(d['onlyList'], close=d['close'])}</div><div class='cap'>{cap}</div></div>""",
        "22_notification_no_list": f"""
          <div class='scr lock'><div class='top'><span>Iliad</span><span>🔋 82%</span></div>
          <div class='clock'>17:42</div><div class='date'>venerdì 6 novembre</div>
          <div class='list'>{_notif(d['season'], close=d['close'])}</div><div class='cap'>{cap}</div></div>""",
        "23_notifications_after_shopping_and_peak": f"""
          <div class='scr shade'><div class='qs'><div class='on'></div><div></div><div class='on'></div><div></div></div>
          <div class='list'>{_notif({'title': d['storage']['title'], 'body': d['storage']['body']}, expanded=False, when='ora')}
          {_notif(d['peak'], when='1 dic, 09:00')}</div><div class='cap'>{cap}</div></div>""",
    }
    for name, body in pages.items():
        page = browser.new_page(viewport={"width": W, "height": H}, device_scale_factor=2)
        page.set_content(f"<html><head><meta charset='utf-8'><style>{CSS}</style></head><body>{body}</body></html>")
        page.wait_for_timeout(400)
        page.screenshot(path=str(OUT / f"{name}.png"))
        page.close()
        print("ok", name)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    only = set(sys.argv[1:])
    plan = [
        # name, prefs, actions, dark, query, height
        ("01_home_grid", {}, [], False, "", H),
        ("02_home_list_climacteric", {"homeViewMode": "list"}, [], False, "", H),
        ("03_home_calendar", {"homeViewMode": "calendar"}, [], False, "", H),
        ("04_legend", {}, [("click", 195, 120), ("wait", 1200)], False, "", H),
        ("05_help_climacteric", {"homeViewMode": "list"}, [("click", 254, 315), ("wait", 1200)], False, "", H),
        ("06_shopping_mode_on", {"shoppingModeActive": True}, [], False, "", H),
        ("07_home_dark", {"themeMode": "dark"}, [], True, "", H),
        ("08_home_calendar_dark", {"homeViewMode": "calendar", "themeMode": "dark"}, [], True, "", H),
        ("10_detail_tomato_full", {}, [], False, "food=pomodoro_tomato", 3900),
        ("11_detail_apple_full", {}, [], False, "food=mela_apple", 3900),
        ("12_detail_chickpea_estimate", {"climaticZone": "pannonian"}, [], False, "food=cece_chickpea", 3400),
        ("13_detail_missing_data", {"climaticZone": "pannonian", "allowApproximateSeasonality": False},
         [], False, "food=cece_chickpea", 3400),
        ("14_detail_garlic_dark", {"themeMode": "dark"}, [], True, "food=aglio_garlic", 3900),
        ("15_shopping_list", {}, [], False, "tab=1", 1700),
        ("16_how_to_store", {}, [], False, "route=storage", 4200),
        ("17_settings_full", {"storageTipsDelayMinutes": 10}, [], False, "tab=2", 3000),
        ("18_detail_sections", {"detailSectionModes": ["nutrition:collapsed", "garden:collapsed", "recipes:hidden"]},
         [], False, "route=sections", 1300),
        ("19_detail_custom_sections",
         {"detailSectionModes": ["nutrition:collapsed", "sustainability:collapsed", "garden:collapsed",
                                 "curiosities:collapsed", "recipes:hidden"],
          "detailSectionOrder": ["calendar", "buyStore", "varieties", "nutrition", "sustainability",
                                 "garden", "curiosities", "recipes", "links"]},
         [], False, "food=pomodoro_tomato", 2600),
        ("37_climate_zones_map", {}, [], False, "help=eufic_zones", 1500),
        ("39_gallery_full_screen", {}, [("click", 195, 150), ("wait", 1500)], False, "food=pomodoro_tomato", H),
        ("40_advanced_filters_dark", {"themeMode": "dark"}, [("click", 281, 160), ("wait", 1200)], True, "", 1300),
        ("41_shopping_list_empty", {"shoppingListIds": []}, [], False, "tab=1", H),
        ("42_settings_custom_dark", {"themeMode": "dark", "backdropPalette": "custom",
         "backdropCustomTop": 0xFF64B5F6, "backdropCustomBottom": 0xFFF06292, "frostStrength": 0.0}, [], True, "tab=2", 3600),
        ("43_detail_artichoke_atlantic", {"climaticZone": "atlantic"}, [], False, "food=carciofo_artichoke", 3600),
        ("44_help_perishability", {}, [], False, "help=perishability", 1700),
        ("45_help_useful_links", {}, [], False, "help=useful_links", 1500),
        ("46_detail_barley_carbohydrates", {}, [], False, "food=orzo_barley", 3600),
        ("47_help_carbohydrates", {}, [], False, "help=available_carbohydrates", 1500),
        ("49_detail_black_salsify_inulin", {}, [], False, "food=scorzonera_black_salsify", 3600),
        ("50_detail_okra_difference", {}, [], False, "food=gombo_okra", 3600),
        ("51_help_inulin", {}, [], False, "help=inulin", 1500),
        ("53_detail_wheat_allergens", {}, [], False, "food=grano_duro_durum_wheat", 3600),
        ("54_detail_broad_bean_favism", {}, [], False, "food=fava_broad_bean", 3600),
        ("59_list_calculator_other_items", {"customShoppingItems": ['{"id":"c1","text":"Latte","done":false}', '{"id":"c2","text":"Pane","done":false}', '{"id":"c3","text":"Uova","done":true}']}, [("click", 132, 402), ("wait", 1200)], False, "tab=1", 2200),
        ("60_list_calculator_en", {"language": "en"}, [("click", 132, 384), ("wait", 1200)], False, "tab=1", 2200),
        ("38_climate_zones_map_dark", {"themeMode": "dark"}, [], True, "help=eufic_zones", 1500),
        ("34_family_solanaceae", {}, [], False, "family=Solanaceae", H),
        ("35_months_january_centred", {}, [], False, "month=1", H),
        ("36_months_december_centred_dark", {"themeMode": "dark"}, [], True, "month=12", H),
        ("30_no_data_section_closed", {"climaticZone": "atlantic", "homeViewMode": "list"},
         [("scroll", 60000), ("wait", 800), ("scroll", 60000)], False, "", H),
        ("31_filter_include_no_data", {"climaticZone": "atlantic"}, [("click", 281, 160), ("wait", 1200)], False, "", 1250),
        ("32_detail_reference_mediterranean", {"climaticZone": "atlantic"}, [], False, "food=cardo_cardoon", 1500),
        ("33_detail_reference_italy", {"climaticZone": "atlantic"}, [], False, "food=cima_di_rapa_turnip_greens", 1500),
        # Welcome tour: first launch, then each page
        ("70_tour_first_launch", {"onboardingSeen": False, "language": "it"}, [], False, "", H),
        *[(f"7{i}_tour_page_{i}", {}, [], False, f"route=onboarding&page={i - 1}", H) for i in range(2, 8)],
        ("78_tour_welcome_dark", {"onboardingSeen": False, "language": "it", "themeMode": "dark"}, [], True, "", H),
        ("79_tour_privacy_dark", {"themeMode": "dark"}, [], True, "route=onboarding&page=5", H),
        # Climate zone screen after the tour (first launch only)
        ("80_climate_zone_first_launch", {"climateSetupDone": False}, [], False, "", H),
        ("81_climate_zone_first_launch_dark", {"climateSetupDone": False, "themeMode": "dark"}, [], True, "", H),
        # "What You Eat" in Sustainability: both lines (asparagus), only "discarded" (apple)
        ("82_detail_what_you_eat", {}, [], False, "food=asparago_asparagus", 3900),
        ("83_detail_what_you_eat_dark", {"themeMode": "dark"}, [], True, "food=mela_apple", 3900),
        # Where It Is Grown in Italy (ISTAT) and Field Growth Stages (EFSA) in the Growing Calendar
        ("89_detail_where_grown", {"language": "it"}, [], False, "food=pomodoro_tomato", 4400),
        ("90_detail_where_grown_dark", {"themeMode": "dark", "language": "it"}, [], True, "food=cavolfiore_cauliflower", 4400),
        ("91_detail_field_stages_barley", {"language": "it"}, [], False, "food=orzo_barley", 4400),
        ("93_detail_storage_note_garlic_continental", {"climaticZone": "continental", "language": "it"}, [], False,
         "food=aglio_garlic", 1800),
        # "From Storage" state (warehouse icon, brown)
        ("96_from_storage_barley", {"language": "it"}, [], False, "food=orzo_barley", 1500),
        ("97_from_storage_kiwi", {"language": "it"}, [], False, "food=kiwi_kiwifruit", 1500),
        ("98_from_storage_pear_dark", {"language": "it", "themeMode": "dark"}, [], True, "food=pera_pear", 1500),
        ("99_from_storage_legend", {"language": "it"}, [("click", 195, 120), ("wait", 1200)], False, "", 1300),
        ("100_from_storage_filters", {"language": "it"}, [("click", 281, 160), ("wait", 1200)], False, "", 1300),
        ("101_storage_note_garlic", {"language": "it"}, [], False, "food=aglio_garlic", 1500),
        ("102_storage_note_pumpkin", {"language": "it"}, [], False, "food=zucca_pumpkin", 1500),
        ("92_detail_field_stages_potato_atlantic", {"climaticZone": "atlantic", "language": "en"}, [], False,
         "food=patata_potato", 4400),
    ]
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=EDGE, headless=True)
        for name, prefs, actions, dark, query, height in plan:
            if only and name not in only:
                continue
            shot(browser, name, prefs, actions, dark, query, height)
        if not only or any(n.startswith("2") for n in only):
            render_notifications(browser)
        browser.close()


if __name__ == "__main__":
    main()
