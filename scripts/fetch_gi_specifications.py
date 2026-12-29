"""Downloads the specifications of the PDO/PGI products cited in the database -> data/raw/gi_specifications/

For every label in italian_varieties_and_territories.dop_igp_labels it reads the public record of the EU register and
saves the Italian product specification, the Italian summary sheet and the Italian text published in the Official Journal
of the EU, C series (Publications Office service). The harvest sentences are
listed in harvest_sentences.json, to be read by eye: nothing is written to the database from here.
Usage:  python scripts/fetch_gi_specifications.py            (skips what is already in the cache)
Needs:  data/raw/eambrosia_it.json (fetch_eambrosia.py) and pymupdf
"""
import html
import re
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote, unquote

import pymupdf

from common import DATA, RAW, SESSION, load_json, save_json

API = "https://ec.europa.eu/geographical-indications-register/eambrosia-public-api/api/"
PAGE = "https://ec.europa.eu/agriculture/eambrosia/geographical-indications-register/details/"
OUT = RAW / "gi_specifications"
CELLAR = "http://publications.europa.eu/resource/"
MONTHS = "gennaio|febbraio|marzo|aprile|maggio|giugno|luglio|agosto|settembre|ottobre|novembre|dicembre"
HARVEST = re.compile(r"raccolt|raccogli|matur|commercializ|immess|immission", re.I)


def norm(s):
    s = unicodedata.normalize("NFKD", s.lower()).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def labels(db):
    for it in db["items"]:
        for lab in (it.get("italian_varieties_and_territories") or {}).get("dop_igp_labels") or []:
            yield it["id"], re.sub(r"\s+(DOP|IGP|STG)$", "", lab)


def journal_ref(uri):
    """Identifier of a C-series publication in the Publications Office service, or None (L series: only the regulation)."""
    u = unquote(uri or "")
    if m := re.search(r"CELEX:(5\d{4}XC\d+(?:\(\d+\))?)", u):
        return "celex/" + quote(m[1], safe="")
    if m := re.search(r"eli/C/(\d{4})/(\d+)/oj", u):
        return f"oj/C_{m[1]}{int(m[2]):05d}"
    if m := re.search(r"(OJ\.C_\.\d{4}\.\d+\.01\.\d{4}\.01)", u):
        return f"uriserv/{m[1]}.ITA"
    return None


def journal_text(ref):
    for accept in ("application/xhtml+xml", "text/html", "application/pdf;type=pdfa1a", "application/pdf;type=pdfa2a", "application/pdf"):
        r = SESSION.get(CELLAR + ref, headers={"Accept": accept, "Accept-Language": "ita"}, timeout=90)
        if not r.ok:
            continue
        if r.content[:4] == b"%PDF":
            with pymupdf.open(stream=r.content, filetype="pdf") as pdf:
                return "\n".join(p.get_text() for p in pdf)
        return html.unescape(re.sub(r"<[^>]+>", " ", r.content.decode("utf-8", "replace")))
    return None


def get_docs(row):
    """Record of one label and the text of its Italian documents."""
    path = OUT / f"{row['id']}.json"
    if path.exists():
        return load_json(path)
    d = SESSION.get(f"{API}gi-applications/id/{row['id']}?lang=it", timeout=60).json()
    docs = []
    for kind, key in (("specification", "productSpecifications"), ("summary_sheet", "summarySheets")):
        for a in d.get(key) or []:
            if kind == "summary_sheet" and not re.search(r"_IT(_O)?\.pdf$", a["text"], re.I):
                continue
            rec = {"kind": kind, "file": a["text"], "attachment": a["uri"], "text": None}
            if not str(a["uri"]).isdigit():          # link to another site: kept as a reference only
                docs.append(rec)
                continue
            r = SESSION.get(f"{API}v1/attachments/{a['uri']}", timeout=120)
            if r.ok and r.content[:4] == b"%PDF":
                (OUT / f"{row['id']}_{a['uri']}.pdf").write_bytes(r.content)
                with pymupdf.open(stream=r.content, filetype="pdf") as pdf:
                    rec["text"] = "\n".join(p.get_text() for p in pdf)
            docs.append(rec)
    for p in d.get("publications") or []:
        if ref := journal_ref(p.get("uri")):
            docs.append({"kind": "official_journal", "file": p["text"], "attachment": p["uri"], "text": journal_text(ref)})
    rec = {"id": row["id"], "name": row["protectedName"], "page": PAGE + row["appUniqueId"], "docs": docs,
           "publications": [{k: p.get(k) for k in ("text", "uri", "date")} for p in d.get("publications") or []]}
    save_json(path, rec)
    return rec


def sentences(text):
    text = re.sub(r"-\s*\n\s*", "", text)
    text = re.sub(r"\s+", " ", text)
    for s in re.split(r"(?<=[.;])\s+", text):
        if re.search(MONTHS, s, re.I) and HARVEST.search(s):
            yield s.strip()[:600]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    reg = {norm(r["protectedName"]): r for r in load_json(RAW / "eambrosia_it.json")["items"]
           if r["geographicalIndicatorTypeCode"] in ("DOP", "IGP")}
    pairs, missing = {}, []
    for pid, name in labels(load_json(DATA / "database.json")):
        row = reg.get(norm(name)) or next((r for k, r in reg.items() if norm(name) in k.split(" o ")[0]), None)
        if row:
            pairs.setdefault(row["id"], (row, []))[1].append(pid)
        else:
            missing.append((pid, name))
    with ThreadPoolExecutor(6) as ex:
        recs = list(ex.map(lambda p: get_docs(p[0]), pairs.values()))
    out = []
    for rec, (_, pids) in zip(recs, pairs.values()):
        found = []
        for d in rec["docs"]:
            found += [{"document": d["file"], "kind": d["kind"], "ref": d["attachment"], "text": s} for s in sentences(d["text"] or "")]
        out.append({"products": pids, "label": rec["name"], "page": rec["page"], "sentences": found,
                    "chars": sum(len(d["text"] or "") for d in rec["docs"]), "documents": len(rec["docs"])})
    save_json(OUT / "harvest_sentences.json", out)
    print("labels", len(pairs), "| not in the register:", missing)
    print("with harvest sentences:", sum(1 for o in out if o["sentences"]),
          "| scanned PDFs without text:", [o["label"] for o in out if o["chars"] < 500])


if __name__ == "__main__":
    main()
