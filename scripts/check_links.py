"""Checks that every URL stored in data/database.json still answers and shows the expected page.

- Web pages: one GET per URL (one request at a time per host, with a pause), recording HTTP status, final URL
  after redirects, content type and page title. A page that answers 200 but lost its content (redirect to a home
  page) is recognised by reading the final URL and the title.
- Wikimedia Commons photos: Commons API in batches of 50 (existence, licence and author of the file).
- Pixabay photos: official API (key in .env).
- 401/403 from Unsplash, World Flora Online, USDA and UC Davis are blocks against scripts, 404 from fdc.nal.usda.gov is a
  page built by JavaScript: these must be read through the APIs or in a browser before calling a link broken.
Results are cached in data/raw/link_check.json (local only): a second run only repeats failed URLs, unless --all.
Usage:  python scripts/check_links.py [--all] [--host example.org]
"""
import html
import re
import subprocess
import sys
import tempfile
import threading
import time
from collections import defaultdict
from pathlib import Path
from urllib.parse import unquote, urlsplit

from common import DATA, RAW, env, http_get, load_json, save_json

OUT = RAW / "link_check.json"
BROWSER_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"
PAUSE = 0.7
LOCK = threading.Lock()


def collect(db):
    """url -> {paths, items}"""
    urls = defaultdict(lambda: {"paths": set(), "items": set()})

    def walk(o, p, iid):
        if isinstance(o, dict):
            for k, v in o.items():
                if k != "data_completeness":
                    walk(v, f"{p}.{k}", iid)
        elif isinstance(o, list):
            for v in o:
                walk(v, p, iid)
        elif isinstance(o, str):
            for u in re.findall(r"https?://[^\s\"<>]+", o):
                u = u.rstrip(".,;)") if u.count("(") < u.count(")") else u.rstrip(".,;")
                urls[u]["paths"].add(p)
                if iid:
                    urls[u]["items"].add(iid)
    for it in db["items"]:
        walk(it, "item", it["id"])
    walk(db["metadata"], "metadata", None)
    return urls


def fetch(url):
    """GET through curl.exe (Windows certificate store); returns status, final URL, type, title and text."""
    with tempfile.NamedTemporaryFile(delete=False) as t:
        tmp = Path(t.name)
    try:
        r = subprocess.run(["curl.exe", "-s", "-L", "--compressed", "--max-time", "60", "--max-filesize", "80000000",
                            "-A", BROWSER_UA, "-H", "Accept-Language: it,en;q=0.8", "-o", str(tmp),
                            "-w", "%{http_code}|%{content_type}|%{url_effective}|%{size_download}", url.split("#")[0]],
                           capture_output=True, timeout=90)
        code, ctype, final, size = r.stdout.decode("utf-8", "replace").split("|", 3)
        body = tmp.read_bytes() if tmp.exists() else b""
    except subprocess.TimeoutExpired:
        return {"status": 0, "error": "timeout"}, ""
    finally:
        tmp.unlink(missing_ok=True)
    out = {"status": int(code), "type": ctype, "final": final, "size": int(size)}
    if r.returncode:
        out["error"] = f"curl exit {r.returncode}"
    text = ""
    if "html" in ctype or "json" in ctype or "xml" in ctype:
        raw = body.decode("utf-8", "replace")
        m = re.search(r"<title[^>]*>(.*?)</title>", raw, re.S | re.I)
        out["title"] = html.unescape(re.sub(r"\s+", " ", m.group(1))).strip()[:150] if m else None
        text = html.unescape(re.sub(r"<(script|style)\b.*?</\1>|<[^>]+>", " ", raw, flags=re.S | re.I))
    elif "pdf" in ctype:
        out["title"] = "PDF" if body[:5] == b"%PDF-" else "not a PDF"
    return out, text


def web(urls, res):
    hosts, same = defaultdict(list), defaultdict(list)      # URLs that differ only by #page are fetched once
    for u in urls:
        same[u.split("#")[0]].append(u)
    for base in same:
        hosts[urlsplit(base).netloc].append(base)

    def run(lst):
        for u in lst:
            out, text = fetch(u)
            out["checked"] = time.strftime("%Y-%m-%d")
            out["text_length"] = len(re.sub(r"\s+", " ", text))
            out["excerpt"] = re.sub(r"\s+", " ", text)[:3000]
            with LOCK:
                for full in same[u]:
                    res[full] = out
                if len(res) % 50 == 0:
                    save_json(OUT, dict(res))
            time.sleep(PAUSE)
    threads = [threading.Thread(target=run, args=(lst,)) for lst in hosts.values()]
    for t in threads:
        t.start()
    for t in threads:
        t.join()


def commons(urls, res):
    title = {u: unquote(u.split("/wiki/", 1)[1]).replace("_", " ") for u in urls if "/wiki/" in u}
    lst = sorted(title)
    for i in range(0, len(lst), 50):
        chunk = lst[i:i + 50]
        r = http_get("https://commons.wikimedia.org/w/api.php", params={
            "action": "query", "format": "json", "prop": "imageinfo", "iiprop": "extmetadata|size|url",
            "iiextmetadatafilter": "LicenseShortName|Artist|LicenseUrl", "redirects": 1,
            "titles": "|".join(title[u] for u in chunk)}, timeout=90).json()
        q = r.get("query", {})
        ren = {n["from"]: n["to"] for n in q.get("normalized", []) + q.get("redirects", [])}
        pages = {p["title"]: p for p in q.get("pages", {}).values()}
        for u in chunk:
            t = title[u]
            for _ in range(3):
                t = ren.get(t, t)
            p = pages.get(t)
            info = ((p or {}).get("imageinfo") or [{}])[0]
            em = info.get("extmetadata") or {}
            ok = p is not None and "missing" not in p
            res[u] = {"status": 200 if ok else 404, "title": t, "checked": time.strftime("%Y-%m-%d"),
                      "license": (em.get("LicenseShortName") or {}).get("value"),
                      "license_url": (em.get("LicenseUrl") or {}).get("value"),
                      "author": html.unescape(re.sub(r"<[^>]+>", "", (em.get("Artist") or {}).get("value", ""))).strip()[:200]}


def pixabay(urls, res):
    key = env("PIXABAY_API_KEY") or env("PIXABAY_KEY")
    ids = {u: m.group(1) for u in urls if (m := re.search(r"-?(\d+)/?$", u))}
    lst = sorted(ids)
    for i in range(0, len(lst)):
        u = lst[i]
        r = http_get("https://pixabay.com/api/", params={"key": key, "id": ids[u]}, pause=0.75)
        hit = (r.json().get("hits") or [None])[0] if r.status_code == 200 else None
        res[u] = {"status": 200 if hit else (404 if r.status_code in (200, 400) else r.status_code),
                  "author": hit and hit["user"], "title": hit and hit["tags"], "checked": time.strftime("%Y-%m-%d")}
        if i % 50 == 0:
            with LOCK:
                save_json(OUT, dict(res))


def main():
    db = load_json(DATA / "database.json")
    urls = collect(db)
    res = {} if "--all" in sys.argv or not OUT.exists() else load_json(OUT)
    host = sys.argv[sys.argv.index("--host") + 1] if "--host" in sys.argv else None
    todo = [u for u in urls if (res.get(u) or {}).get("status") != 200 and (not host or urlsplit(u).netloc == host)]
    print(f"{len(urls)} unique URLs, {len(todo)} to check", flush=True)
    com = [u for u in todo if re.match(r"https://commons\.wikimedia\.org/wiki/File(:|%3A)", u)]
    pix = [u for u in todo if re.match(r"https://pixabay\.com/(?:[a-z]+/)?(photos|illustrations|vectors)/", u)]
    commons(com, res)
    print("commons done", flush=True)
    tp = threading.Thread(target=pixabay, args=(pix, res))
    tp.start()
    web([u for u in todo if u not in set(com) | set(pix)], res)
    tp.join()
    for u in list(res):
        if u not in urls:
            del res[u]
    save_json(OUT, res)
    bad = [(u, r) for u, r in res.items() if r.get("status") != 200]
    print(f"answering: {len(res) - len(bad)}; not answering: {len(bad)}")
    for u, r in sorted(bad, key=lambda x: (urlsplit(x[0]).netloc, x[0])):
        print(f"  {r.get('status')} {r.get('error', '')} {u}  [{', '.join(sorted(urls[u]['items'])[:3])}]")


if __name__ == "__main__":
    main()
