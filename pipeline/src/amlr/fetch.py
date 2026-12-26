"""Per-source record retrieval. Each run writes, under data/raw/:

  <source>-<date>.raw.jsonl   raw payload items (one per line, as returned)
  <source>-<date>.jsonl       normalized records (amlr.schema.Record shape)

and a dated strategy file under protocol/search_strategies/ with the query, counts, and
payload hash.
"""

from __future__ import annotations

import hashlib
import html
import json
import os
import random
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
from http.client import HTTPException
from itertools import product
from pathlib import Path
from typing import Callable, Iterator

from . import __version__, search
from .search import (
    ARXIV_RPS, MAILTO, RAW, pubmed_window, window_note, SYNTAX, _abstract_from_inverted, ads_token, ads_url, arxiv_url,
    europepmc_url, hal_url, http, load_concepts, matches, methods, openalex_url, PREPRINT_FILTER, render, render_arxiv,
    require_mailto, write_strategy,
)

Item = tuple[dict, dict]  # (normalized record, raw item)


# ---------------------------------------------------------------- OpenAlex (credit-metered)

class CreditsExhausted(RuntimeError):
    pass


def _header_num(headers, name: str) -> float | None:
    try:
        return float((headers or {}).get(name))
    except (TypeError, ValueError):
        return None


def _openalex_get(url: str) -> dict:
    """GET without the HttpClient's Retry-After sleep: OpenAlex answers 429 with resets of hours.

    Since 2026 OpenAlex meters a daily budget (free key: 1 USD a day) and reports it in
    X-RateLimit-Remaining and X-RateLimit-Credits-Used (cost of this request). The units are not
    documented, so the stop rule compares the two: pause when fewer than three such requests remain.
    """

    req = urllib.request.Request(url, headers={"User-Agent": f"amlr/0.0.1 (mailto:{MAILTO})"})
    for attempt in range(6):
        time.sleep(1.0)  # OpenAlex also enforces a short-term burst limit on search requests
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                remaining = _header_num(r.headers, "x-ratelimit-remaining")
                cost = _header_num(r.headers, "x-ratelimit-credits-used")
                data = json.load(r)
            if remaining is not None and cost and remaining < 3 * cost:
                data["_amlr_stop"] = f"daily budget nearly used up ({remaining:g} left)"
            return data
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                raise PermissionError(f"OpenAlex refused the request (HTTP {e.code}): OPENALEX_API_KEY is missing "
                                      "or wrong; copy your free key from openalex.org/settings/api") from e
            if e.code == 429:
                try:
                    body = e.read().decode("utf-8", "replace")
                except Exception:
                    body = ""
                remaining = _header_num(e.headers, "x-ratelimit-remaining")
                if "daily_budget" in body or (remaining is not None and remaining <= 0):
                    reset = (e.headers or {}).get("x-ratelimit-reset")
                    raise CreditsExhausted(f"OpenAlex daily budget used up; it resets in {reset} s "
                                           "(midnight UTC)") from e
            if (e.code == 429 or e.code >= 500) and attempt < 5:
                # Burst limit (budget left) or transient server error: back off and retry.
                wait = _header_num(e.headers, "Retry-After") or min(120, 15 * 2**attempt)
                time.sleep(wait)
                continue
            if e.code == 429:
                raise CreditsExhausted("OpenAlex 429 persisted after backoff") from e
            raise
        except (OSError, HTTPException, json.JSONDecodeError):  # dropped connection, timeout, cut-off body
            if attempt == 5:
                raise
            time.sleep(min(120, 15 * 2**attempt))
    raise AssertionError("unreachable")


def _openalex_record(w: dict) -> dict:
    loc = (w.get("primary_location") or {}).get("source") or {}
    wid = w["id"].rsplit("/", 1)[-1]
    return {
        "id": f"openalex:{wid}",
        "title": w.get("display_name") or "",
        "authors": [a["author"]["display_name"] for a in w.get("authorships", []) if a.get("author")],
        "year": w.get("publication_year"),
        "venue": loc.get("display_name"),
        "doi": (w.get("doi") or "").replace("https://doi.org/", "") or None,
        "abstract": _abstract_from_inverted(w.get("abstract_inverted_index")),
        "keywords": [k["display_name"] for k in w.get("keywords", []) if k.get("display_name")],
        "type": w.get("type"),
        "source_ids": {"openalex": wid},
    }


OPENALEX_PER_PAGE = 100


def fetch_openalex(out_dir: Path = RAW) -> dict:
    """Resumable: the next cursor is checkpointed after every page; rerun to continue."""

    q = render(load_concepts(), SYNTAX["openalex"])
    state_path = out_dir / "openalex.state.json"
    state = json.loads(state_path.read_text()) if state_path.exists() else {}
    fresh = state.get("query") != q or state.get("done") or state.get("per_page") != OPENALEX_PER_PAGE
    if fresh:
        state = {"query": q, "cursor": "*", "started": _now().isoformat(timespec="seconds"),
                 "stamp": _now().date().isoformat(), "n": 0, "done": False, "per_page": OPENALEX_PER_PAGE}
    raw_path = out_dir / f"openalex-{state['stamp']}.raw.jsonl"
    rec_path = out_dir / f"openalex-{state['stamp']}.jsonl"
    out_dir.mkdir(parents=True, exist_ok=True)
    if fresh:  # pages are appended below, so a new pull must not add to an earlier one of the same day
        raw_path.unlink(missing_ok=True)
        rec_path.unlink(missing_ok=True)
    stop = None
    try:
        while state["cursor"]:
            # OpenAlex allows at most 100 results per page and needs an API key (OPENALEX_API_KEY)
            # for cursor paging past the first page (policy since Feb 2026).
            page = _openalex_get(openalex_url(q, per_page=OPENALEX_PER_PAGE, cursor=state["cursor"]))
            with raw_path.open("a", encoding="utf-8") as rf, rec_path.open("a", encoding="utf-8") as pf:
                for w in page["results"]:
                    rf.write(json.dumps(w, ensure_ascii=False, sort_keys=True) + "\n")
                    rec = _openalex_record(w) | {"provenance": _prov("openalex", state["stamp"])}
                    pf.write(json.dumps(rec, ensure_ascii=False) + "\n")
            state["n"] += len(page["results"])
            state["cursor"] = page["meta"].get("next_cursor") if page["results"] else None
            state_path.write_text(json.dumps(state, indent=2))
            if page.get("_amlr_stop"):
                stop = page["_amlr_stop"]
                break
    except CreditsExhausted as e:
        stop = str(e)
    if stop:
        return {"source": "openalex", "records_so_far": state["n"], "paused": stop,
                "resume": "rerun `amlr fetch openalex` after the credit reset"}
    state["done"] = True
    state_path.write_text(json.dumps(state, indent=2))
    sha = _file_sha(raw_path)
    write_strategy("openalex", q + window_note(), state["n"], sha, datetime.fromisoformat(state["started"]))
    return {"source": "openalex", "records": state["n"], "records_file": str(rec_path)}


# ---------------------------------------------------------------- arXiv

_ATOM = {"a": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom",
         "os": "http://a9.com/-/spec/opensearch/1.1/"}


def _arxiv_items(q: str) -> Iterator[Item]:
    client = http(ARXIV_RPS, retries=8)  # arXiv's 429s can last minutes: about 4 min of backoff
    start, page_size, total = 0, 200, None
    while total is None or start < total:
        root = ET.fromstring(client.fetch_text(arxiv_url(q, start=start, max_results=page_size)))
        total = int(root.find("os:totalResults", _ATOM).text)
        entries = root.findall("a:entry", _ATOM)
        if not entries:
            break
        for e in entries:
            abs_id = e.find("a:id", _ATOM).text.rsplit("/abs/", 1)[-1]
            base_id = re.sub(r"v\d+$", "", abs_id)
            doi = e.find("arxiv:doi", _ATOM)
            jref = e.find("arxiv:journal_ref", _ATOM)
            text = lambda tag: " ".join((e.find(tag, _ATOM).text or "").split())
            raw = {"arxiv_id": abs_id, "title": text("a:title"), "summary": text("a:summary"),
                   "published": e.find("a:published", _ATOM).text,
                   "authors": [a.find("a:name", _ATOM).text for a in e.findall("a:author", _ATOM)],
                   "categories": [c.get("term") for c in e.findall("a:category", _ATOM)],
                   "doi": doi.text if doi is not None else None,
                   "journal_ref": jref.text if jref is not None else None}
            yield {
                "id": f"arxiv:{base_id}", "title": raw["title"], "authors": raw["authors"],
                "year": int(raw["published"][:4]), "venue": raw["journal_ref"] or "arXiv",
                "doi": raw["doi"], "arxiv_id": base_id, "abstract": raw["summary"],
                "keywords": raw["categories"], "type": "preprint", "source_ids": {"arxiv": base_id},
            }, raw
        start += len(entries)


def _arxiv_multi_items(queries: list[str]) -> Iterator[Item]:
    """Run each arXiv sub-query (search.render_arxiv) and merge the results by arXiv ID."""

    seen: set[str] = set()
    for q in queries:
        for rec, raw in _arxiv_items(q):
            if rec["arxiv_id"] not in seen:
                seen.add(rec["arxiv_id"])
                yield rec, raw


# ---------------------------------------------------------------- PubMed

def _pubmed_items(q: str) -> Iterator[Item]:
    client = http(3.0)
    base = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
    es = client.fetch_json(base + "esearch.fcgi?" + urllib.parse.urlencode(
        {"db": "pubmed", "term": q, "retmode": "json", "usehistory": "y", "retmax": 0, "tool": "amlr"}
        | pubmed_window()))["esearchresult"]
    total, webenv, key = int(es["count"]), es["webenv"], es["querykey"]
    for start in range(0, total, 200):
        xml_text = client.fetch_text(base + "efetch.fcgi?" + urllib.parse.urlencode(
            {"db": "pubmed", "WebEnv": webenv, "query_key": key, "retstart": start, "retmax": 200,
             "retmode": "xml", "tool": "amlr"}))
        for art in ET.fromstring(xml_text).findall("PubmedArticle"):
            pmid = art.findtext("MedlineCitation/PMID")
            a = art.find("MedlineCitation/Article")
            title = "".join(a.find("ArticleTitle").itertext()) if a is not None else ""
            abstract = " ".join("".join(t.itertext()) for t in a.findall("Abstract/AbstractText")) if a is not None else ""
            authors = [f"{x.findtext('ForeName', '')} {x.findtext('LastName', '')}".strip()
                       for x in (a.findall("AuthorList/Author") if a is not None else [])]
            year = art.findtext("MedlineCitation/Article/Journal/JournalIssue/PubDate/Year") or \
                (art.findtext("MedlineCitation/Article/Journal/JournalIssue/PubDate/MedlineDate") or "")[:4]
            doi = next((i.text for i in art.findall("PubmedData/ArticleIdList/ArticleId") if i.get("IdType") == "doi"), None)
            kws = [k.text for k in art.findall("MedlineCitation/KeywordList/Keyword") if k.text]
            raw = {"pmid": pmid, "xml": ET.tostring(art, encoding="unicode")}
            yield {
                "id": f"pmid:{pmid}", "title": title, "authors": [x for x in authors if x],
                "year": int(year) if str(year).isdigit() else None,
                "venue": art.findtext("MedlineCitation/Article/Journal/Title"), "doi": doi, "pmid": pmid,
                "abstract": abstract or None, "keywords": kws, "type": "article", "source_ids": {"pubmed": pmid},
            }, raw


# ---------------------------------------------------------------- HAL

def _hal_items(q: str) -> Iterator[Item]:
    client = http(3.0)
    start, rows = 0, 500
    while True:
        resp = client.fetch_json(hal_url(q, rows=rows, start=start))["response"]
        for d in resp["docs"]:
            yield {
                "id": f"hal:{d['docid']}", "title": (d.get("title_s") or [""])[0],
                "authors": d.get("authFullName_s") or [], "year": d.get("producedDateY_i"),
                "venue": d.get("journalTitle_s"), "doi": d.get("doiId_s"),
                "abstract": (d.get("abstract_s") or [None])[0], "keywords": d.get("keyword_s") or [],
                "type": d.get("docType_s"), "source_ids": {"hal": str(d["docid"])},
            }, d
        start += rows
        if start >= resp["numFound"]:
            break


# ---------------------------------------------------------------- bioRxiv via Europe PMC

def _biorxiv_items(q: str) -> Iterator[Item]:
    client = http(3.0)
    cursor = "*"
    while True:
        page = client.fetch_json(europepmc_url(q, page_size=1000, cursor=cursor))
        for r in page.get("resultList", {}).get("result", []):
            yield {
                "id": f"epmc:{r['id']}", "title": r.get("title") or "",
                "authors": [a.strip() for a in (r.get("authorString") or "").rstrip(".").split(",") if a.strip()],
                "year": int(r["pubYear"]) if str(r.get("pubYear", "")).isdigit() else None,
                "venue": (r.get("bookOrReportDetails") or {}).get("publisher") or "bioRxiv/medRxiv",
                "doi": r.get("doi"), "abstract": r.get("abstractText"),
                "keywords": [], "type": "preprint", "source_ids": {"europepmc": r["id"]},
            }, r
        nxt = page.get("nextCursorMark")
        if not nxt or nxt == cursor or not page.get("resultList", {}).get("result"):
            break
        cursor = nxt


# ---------------------------------------------------------------- NASA ADS

def _ads_items(q: str) -> Iterator[Item]:
    client = http(2.0)
    headers = {"Authorization": f"Bearer {ads_token()}"}
    start, rows = 0, 2000
    while True:
        resp = client.fetch_json(ads_url(q, rows=rows, start=start), headers)["response"]
        for d in resp["docs"]:
            arxiv = next((i.split(":", 1)[1] for i in d.get("identifier", []) if i.lower().startswith("arxiv:")), None)
            yield {
                "id": f"ads:{d['bibcode']}", "title": (d.get("title") or [""])[0],
                "authors": d.get("author") or [], "year": int(d["year"]) if d.get("year") else None,
                "venue": d.get("pub"), "doi": (d.get("doi") or [None])[0], "arxiv_id": arxiv,
                "abstract": d.get("abstract"), "keywords": d.get("keyword") or [],
                "type": d.get("doctype"), "source_ids": {"ads": d["bibcode"]},
            }, d
        start += rows
        if start >= resp["numFound"]:
            break


# ---------------------------------------------------------------- IEEE Xplore (web export)

IEEE_EXPORTS = RAW / "ieee_exports"


def _ieee_items(export_dir: Path) -> Iterator[Item]:
    """Records from IEEE Xplore exports (one CSV per query), merged by article number (else DOI,
    else title) so a paper found by several queries counts once, as for arXiv's sub-queries.
    `_export_files` lists every query file that found it."""

    merged: dict[str, Item] = {}
    for rec, raw in _ieee_rows(export_dir):
        if rec["id"] in merged:
            merged[rec["id"]][1]["_export_files"].append(raw["_export_file"])
        else:
            merged[rec["id"]] = (rec, raw | {"_export_files": [raw["_export_file"]]})
    yield from merged.values()


def _ieee_rows(export_dir: Path) -> Iterator[Item]:
    """One record per row of the IEEE Xplore 'Export → Search Results → CSV' files, in q1..q4 order."""

    import csv

    for path in sorted(export_dir.glob("q*.csv")):
        with path.open(encoding="utf-8-sig", newline="") as fh:
            for row in csv.DictReader(fh):
                m = re.search(r"arnumber=(\d+)", row.get("PDF Link") or "")
                arnumber = m.group(1) if m else None
                doi = (row.get("DOI") or "").strip() or None
                key = arnumber or doi or "t" + hashlib.sha1((row.get("Document Title") or "").encode()).hexdigest()[:12]
                kws = [k.strip() for f in ("Author Keywords", "IEEE Terms")
                       for k in (row.get(f) or "").split(";") if k.strip()]
                year = (row.get("Publication Year") or "").strip()
                yield {
                    "id": f"ieee:{key}", "title": row.get("Document Title") or "",
                    "authors": [a.strip() for a in (row.get("Authors") or "").split(";") if a.strip()],
                    "year": int(year) if year.isdigit() else None, "venue": row.get("Publication Title"),
                    "doi": doi, "abstract": row.get("Abstract") or None, "keywords": kws,
                    "type": row.get("Document Identifier"),
                    "source_ids": {"ieee": key},
                }, row | {"_export_file": path.name}


def fetch_ieee(out: Path = RAW, export_date: str | None = None) -> dict:
    """Import the CSV exports saved under data/raw/ieee_exports/<date>/ (q1.csv ... q4.csv, one per render_ieee() query)."""

    from .search import render_ieee

    dirs = sorted(p for p in IEEE_EXPORTS.iterdir() if p.is_dir()) if IEEE_EXPORTS.exists() else []
    export_dir = IEEE_EXPORTS / export_date if export_date else (dirs[-1] if dirs else None)
    if not export_dir or not list(export_dir.glob("q*.csv")):
        raise FileNotFoundError("no IEEE exports found; export the render_ieee() queries (q1-q4) as CSV first")
    shas = {p.name: _file_sha(p) for p in sorted(export_dir.glob("q*.csv"))}
    queries = render_ieee(load_concepts())
    items = list(_ieee_items(export_dir))
    rows = dict.fromkeys(shas, 0)
    for _, raw in items:
        for f in raw["_export_files"]:
            rows[f] += 1
    desc = ("IEEE Xplore Command Search (web UI, FAU institutional access), exported via "
            "Export → Search Results → CSV.\n" + "\n".join(f"q{i}: {q}" for i, q in enumerate(queries, 1))
            + f"\nexport files (sha256): {json.dumps(shas)}"
            + f"\nrows per export file: {json.dumps(rows)}; {sum(rows.values())} rows, {len(items)} unique "
            "records after merging by article number (else DOI, else title)")
    return _run("ieee", iter(items), desc, out)


# ---------------------------------------------------------------- Crossref (no Boolean search)

def crossref_subqueries(c: dict) -> list[str]:
    """Relevance queries for every AND-combination plus every phrase; results are filtered locally.

    rs-fMRI term × method term; then, for the fMRI-AND-connectivity branch, the first fMRI and
    connectivity terms with each method term; then dataset name × method term; then each
    composite phrase. Queries that differ
    only by hyphens or case are sent once (Crossref's relevance search treats them alike).
    """

    strip = lambda t: t.rstrip("*")
    meth = methods(c)
    queries = [f"{strip(a)} {strip(b)}" for a, b in product(c["rsfmri"], meth)]
    queries += [f"{strip(c['fmri'][0])} {strip(c['connectivity'][0])} {strip(m)}" for m in meth]
    queries += [f"{strip(d)} {strip(m)}" for d, m in product(c["rs_datasets"], meth)]
    queries += [strip(p) for p in c["composite_phrases"]]
    seen: set[str] = set()
    out = []
    for q in queries:
        key = " ".join(q.replace("-", " ").lower().split())
        if key not in seen:
            seen.add(key)
            out.append(q)
    return out


_TAGS = re.compile(r"<[^>]+>")
# Crossref registers supplementary files, datasets, reviews, and containers that are not reports.
CROSSREF_NON_REPORT = {"component", "dataset", "peer-review", "grant", "database", "standard",
                       "journal", "journal-issue", "journal-volume", "proceedings", "book-series",
                       "report-series", "book-set"}
crossref_skipped: dict[str, int] = {}

CROSSREF_ROWS = 100
CROSSREF_SELECT = "DOI,title,abstract,author,issued,container-title,type,subject"
# Each finished sub-query is saved here at once, so a crash or Ctrl+C loses nothing: the next
# `amlr fetch crossref` fetches only the missing ones. On success the file is renamed
# crossref-<date>.subqueries.jsonl and kept as the per-subquery log.
CROSSREF_CHECKPOINT = "crossref.checkpoint.jsonl"
CROSSREF_RESUME_DAYS = 7  # an older checkpoint is discarded, so one search does not span weeks
# Polite pool: 3 list requests per second and 3 concurrent ones (Crossref, July 2026). Two workers
# and 2.5 requests per second stay below both; AMLR_CROSSREF_WORKERS=1..3 changes the workers.
CROSSREF_RPS = 2.5
CROSSREF_WORKERS = 2
CROSSREF_MAX_STREAK = 5  # this many failed sub-queries in a row means an outage: stop and resume later
CROSSREF_BACKOFF = 5.0  # seconds before the first retry of a request; doubles each time


def _crossref_url(sq: str, rows: int = CROSSREF_ROWS) -> str:
    return "https://api.crossref.org/works?" + urllib.parse.urlencode(
        {"query.bibliographic": sq, "rows": rows, "mailto": MAILTO,
         **({"filter": f"from-index-date:{search.WINDOW}"} if search.WINDOW else {}),
         "select": CROSSREF_SELECT})


def _crossref_abstract(it: dict) -> str | None:
    return html.unescape(_TAGS.sub(" ", it.get("abstract") or "")).strip() or None


def _crossref_keep(c: dict, items: list[dict]) -> list[dict]:
    """The items of one response that can reach the output: reports whose title+abstract match the
    Boolean logic, and non-report types whose title matches (counted as skipped). Dropping the
    rest changes nothing downstream: a DOI has the same type and text in every response."""

    kept = []
    for it in items:
        title = " ".join(it.get("title") or [])
        text = title if it.get("type") in CROSSREF_NON_REPORT else f"{title} {_crossref_abstract(it) or ''}"
        if matches(c, text):
            kept.append(it)
    return kept


def _crossref_items(saved: dict[str, dict], subqueries: list[str]) -> Iterator[Item]:
    """Records in sub-query order, first occurrence of each DOI; non-report types are counted."""

    seen: set[str] = set()
    crossref_skipped.clear()
    for sq in subqueries:
        for it in saved[sq]["items"]:
            doi = it["DOI"].lower()
            if doi in seen:
                continue
            seen.add(doi)
            if it.get("type") in CROSSREF_NON_REPORT:
                crossref_skipped[it["type"]] = crossref_skipped.get(it["type"], 0) + 1
                continue
            issued = (it.get("issued", {}).get("date-parts") or [[None]])[0][0]
            yield {
                "id": f"crossref:{doi}", "title": " ".join(it.get("title") or []),
                "authors": [f"{a.get('given', '')} {a.get('family', '')}".strip() for a in it.get("author", [])],
                "year": issued, "venue": (it.get("container-title") or [None])[0], "doi": doi,
                "abstract": _crossref_abstract(it), "keywords": it.get("subject") or [], "type": it.get("type"),
                "source_ids": {"crossref": doi},
            }, it | {"_subquery": sq}


class _Stopped(Exception):
    pass


class _Gate:
    """One request-rate limit shared by the worker threads."""

    def __init__(self, rps: float) -> None:
        self.interval, self.lock, self.next = 1.0 / rps, threading.Lock(), 0.0

    def wait(self) -> None:
        with self.lock:
            now = time.monotonic()
            slot = max(now, self.next)
            self.next = slot + self.interval
        time.sleep(slot - now)


def _crossref_get(url: str, gate: _Gate, stop: threading.Event, attempts: int = 6) -> dict:
    """One response, retried on dropped connections, timeouts, 429 and 5xx (waits 5 s, 10 s ... 80 s)."""

    req = urllib.request.Request(url, headers={"User-Agent": f"amlr/{__version__} (mailto:{MAILTO})"})
    for attempt in range(attempts):
        if stop.is_set():
            raise _Stopped
        gate.wait()
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                return json.load(r)["message"]
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or attempt == attempts - 1:
                raise
            try:
                wait = min(300.0, float((e.headers or {}).get("Retry-After")))
            except (TypeError, ValueError):
                wait = CROSSREF_BACKOFF * 2**attempt
        except (OSError, HTTPException, json.JSONDecodeError):  # e.g. RemoteDisconnected, timeouts
            if attempt == attempts - 1:
                raise
            wait = CROSSREF_BACKOFF * 2**attempt
        stop.wait(wait + random.uniform(0, 1))  # returns at once when the run is stopping
    raise AssertionError("unreachable")


def _crossref_key(c: dict, subqueries: list[str], rows: int) -> str:
    """Everything that decides what a checkpoint holds; any change starts a new one."""

    blob = json.dumps({"subqueries": subqueries, "rows": rows, "select": CROSSREF_SELECT,
                       "window": search.WINDOW, "concepts": c, "non_report": sorted(CROSSREF_NON_REPORT)},
                      sort_keys=True, default=str)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def _crossref_load(path: Path) -> tuple[dict, dict[str, dict]]:
    """Header and {subquery: saved line} of a checkpoint; a line cut off by a crash is skipped."""

    header: dict = {}
    saved: dict[str, dict] = {}
    with path.open(encoding="utf-8") as fh:
        for i, line in enumerate(fh):
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            if i == 0:
                header = rec
            elif "subquery" in rec:
                saved[rec["subquery"]] = rec
    return header, saved


def _crossref_open(path: Path, key: str) -> tuple[dict, set[str]]:
    """Resume a matching checkpoint younger than CROSSREF_RESUME_DAYS, else start a new one. The
    file is rewritten either way, so a line cut off by a crash cannot spoil the next one."""

    header, saved = _crossref_load(path) if path.exists() else ({}, {})
    started = header.get("started_utc")
    young = bool(started) and _now() - datetime.fromisoformat(started) <= timedelta(days=CROSSREF_RESUME_DAYS)
    if header.get("key") != key or not young:
        header, saved = {"checkpoint": "crossref", "key": key,
                         "started_utc": _now().isoformat(timespec="seconds"), "sessions": 0}, {}
    header["sessions"] = header.get("sessions", 0) + 1
    tmp = path.with_name(path.name + ".tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        fh.write(json.dumps(header) + "\n")
        for rec in saved.values():
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    tmp.replace(path)
    return header, set(saved)


def _say(msg: str) -> None:
    print(msg, flush=True)


def _crossref_fetch_all(c: dict, out_dir: Path, subqueries: list[str], rows: int = CROSSREF_ROWS) -> dict:
    """Fetch every sub-query into the checkpoint, continuing where an earlier run stopped."""

    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / CROSSREF_CHECKPOINT
    header, done = _crossref_open(path, _crossref_key(c, subqueries, rows))
    total = len(subqueries)
    todo = [sq for sq in subqueries if sq not in done]
    workers = max(1, min(3, int(os.environ.get("AMLR_CROSSREF_WORKERS") or CROSSREF_WORKERS)))
    if done:
        _say(f"crossref: resuming; {len(done)}/{total} sub-queries already saved in {path.name} "
             f"(started {header['started_utc']}; delete that file to start over)")
    if todo:
        _say(f"crossref: fetching {len(todo)} sub-queries, {workers} at a time; progress every minute")
    gate, stop = _Gate(CROSSREF_RPS), threading.Event()
    failed: list[str] = []
    streak = fetched = 0
    t0 = last_note = time.monotonic()
    pool = ThreadPoolExecutor(max_workers=workers)
    try:
        futures = {pool.submit(_crossref_get, _crossref_url(sq, rows), gate, stop): sq for sq in todo}
        with path.open("a", encoding="utf-8") as ck:
            for fut in as_completed(futures):
                sq = futures[fut]
                try:
                    msg = fut.result()
                except _Stopped:
                    continue
                except Exception as e:  # this sub-query stays missing; the next run retries it
                    failed.append(f"{sq!r}: {type(e).__name__}: {e}")
                    streak += 1
                    if streak >= CROSSREF_MAX_STREAK:
                        break
                    continue
                streak = 0
                items = msg.get("items") or []
                ck.write(json.dumps({"subquery": sq, "retrieved_utc": _now().isoformat(timespec="seconds"),
                                     "returned": len(items), "total_results": msg.get("total-results"),
                                     "items": _crossref_keep(c, items)}, ensure_ascii=False) + "\n")
                ck.flush()
                done.add(sq)
                fetched += 1
                now = time.monotonic()
                if now - last_note >= 60 or len(done) == total:
                    left = (now - t0) / fetched * (total - len(done)) / 60
                    _say(f"crossref: {len(done)}/{total} sub-queries ({100 * len(done) // total}%), "
                         f"about {left:.0f} min left")
                    last_note = now
    finally:
        stop.set()
        pool.shutdown(wait=False, cancel_futures=True)
    missing = total - len(done)
    if missing:
        why = failed[-1] if failed else "interrupted"
        raise RuntimeError(f"{missing} of {total} sub-queries not fetched yet (last error: {why}). The {len(done)} "
                           f"finished ones are saved in {path}; run `amlr fetch crossref` again for the rest.")
    return header


# ---------------------------------------------------------------- runner

def _now() -> datetime:
    return datetime.now(timezone.utc)


def _prov(source: str, stamp: str) -> dict:
    return {source: {"query_file": f"{source}-{stamp}.txt", "retrieved": stamp}}


def _file_sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _run(source: str, items: Iterator[Item], query: str, out_dir: Path) -> dict:
    run_at = _now()
    stamp = run_at.date().isoformat()
    out_dir.mkdir(parents=True, exist_ok=True)
    raw_path, rec_path = out_dir / f"{source}-{stamp}.raw.jsonl", out_dir / f"{source}-{stamp}.jsonl"
    n = 0
    with raw_path.open("w", encoding="utf-8") as rf, rec_path.open("w", encoding="utf-8") as pf:
        for rec, raw in items:
            rf.write(json.dumps(raw, ensure_ascii=False, sort_keys=True) + "\n")
            pf.write(json.dumps(rec | {"provenance": _prov(source, stamp)}, ensure_ascii=False) + "\n")
            n += 1
    strategy = write_strategy(source, query + window_note(), n, _file_sha(raw_path), run_at)
    return {"source": source, "records": n, "records_file": str(rec_path), "strategy_file": str(strategy)}


# ---------------------------------------------------------------- reader submissions (pull requests)

SUBMISSIONS = RAW.parents[1] / "submissions"  # RAW is <repo>/data/raw


def _submission_items() -> Iterator[Item]:
    """Merged pull-request submissions (submissions/*.yml) as records identified via other methods.
    The abstract comes from Crossref where it has one; the submitter's `why` is kept separately and
    never shown to the screening panel."""

    import yaml

    client = http(1.0)
    for f in sorted(SUBMISSIONS.glob("*.y*ml")):
        if f.name == "TEMPLATE.yml":
            continue
        d = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
        doi = str(d.get("doi") or "").strip().lower().removeprefix("https://doi.org/") or None
        arxiv = str(d.get("arxiv") or "").strip() or None
        abstract = None
        if doi:
            try:
                msg = client.fetch_json(f"https://api.crossref.org/works/{doi}?mailto={MAILTO}")["message"]
                abstract = re.sub(r"<[^>]+>", " ", msg.get("abstract") or "").strip() or None
            except Exception:  # a missing abstract only means the liberal no-abstract rule applies
                pass
        authors = d.get("authors") or []
        yield {
            "id": f"doi:{doi}" if doi else f"arxiv:{arxiv}", "title": str(d.get("title") or ""),
            "authors": authors if isinstance(authors, list) else [a.strip() for a in str(authors).split(";")],
            "year": d.get("year"), "venue": d.get("venue"), "doi": doi, "arxiv_id": arxiv,
            "abstract": abstract, "keywords": [], "type": "submission",
            "source_ids": {"submission": f.name}, "submission": {"file": f.name, "why": d.get("why"),
                                                                  "submitted_by": d.get("submitted_by")},
        }, d


FETCHERS: dict[str, Callable[[Path], dict]] = {
    "openalex": fetch_openalex,
    "arxiv": lambda out: _run("arxiv", _arxiv_multi_items(qs := render_arxiv(load_concepts())),
                              f"{len(qs)} sub-queries, results merged by arXiv ID:\n" + "\n".join(qs), out),
    "pubmed": lambda out: _run("pubmed", _pubmed_items(q := render(load_concepts(), SYNTAX["pubmed"])), q, out),
    "hal": lambda out: _run("hal", _hal_items(q := render(load_concepts(), SYNTAX["hal"])), q, out),
    "europepmc_biorxiv": lambda out: _run(
        "europepmc_biorxiv", _biorxiv_items(q := render(load_concepts(), SYNTAX["europepmc_biorxiv"])),
        f"({q}) AND {PREPRINT_FILTER}", out),
    "ieee": lambda out: fetch_ieee(out),
    "crossref": lambda out: _fetch_crossref(out),
    "submissions": lambda out: _run("submissions", _submission_items(),
                                    "Reader submissions merged via pull request (submissions/*.yml)", out),
}


def _fetch_crossref(out: Path) -> dict:
    c = load_concepts()
    subqueries = crossref_subqueries(c)
    header = _crossref_fetch_all(c, out, subqueries)  # raises while any sub-query is missing
    checkpoint = out / CROSSREF_CHECKPOINT
    _, saved = _crossref_load(checkpoint)
    capped = sum((saved[sq].get("total_results") or 0) > CROSSREF_ROWS for sq in subqueries)
    desc = (f"query.bibliographic, rows={CROSSREF_ROWS} (top hits by relevance), one request per subquery, "
            "then local Boolean filter (amlr.search.matches) on title+abstract. Non-report types skipped: "
            + ", ".join(sorted(CROSSREF_NON_REPORT)) + ".\n"
            f"Retrieved {header['started_utc']} to {max(saved[sq]['retrieved_utc'] for sq in subqueries)} "
            f"in {header['sessions']} session(s); each subquery fetched once. "
            f"{sum(saved[sq]['returned'] for sq in subqueries)} items returned; {capped} of {len(subqueries)} "
            f"subqueries had more than {CROSSREF_ROWS} hits.\nSubqueries:\n" + "\n".join(subqueries))
    result = _run("crossref", _crossref_items(saved, subqueries), desc, out)
    # Matching non-report items are removed before screening; PRISMA reports them as such.
    strategy = Path(result["strategy_file"])
    strategy.write_text(strategy.read_text(encoding="utf-8")
                        + f"\nskipped_non_report_matching_title: {json.dumps(crossref_skipped)}\n", encoding="utf-8")
    checkpoint.replace(out / f"{strategy.stem}.subqueries.jsonl")
    return result | {"skipped_non_report": dict(crossref_skipped)}


def fetch(source: str, out_dir: Path = RAW) -> dict:
    require_mailto()
    return FETCHERS[source](out_dir)
