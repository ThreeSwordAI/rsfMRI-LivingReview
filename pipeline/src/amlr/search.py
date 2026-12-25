"""Render the frozen concept blocks into per-source queries; count and fetch records.

Logic (PROTOCOL §5): ((RSFMRI) OR ((FMRI) AND (CONNECTIVITY)) OR (RS_DATASETS)) AND (DEEP_LEARNING OR
FOUNDATION_MODELS) OR (PHRASES).
Each source has its own syntax for fields, phrases, and truncation; `Syntax` captures that.
"""

from __future__ import annotations

import hashlib
import json
import os
import time
import urllib.parse
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Iterator

import yaml
from . import __version__
from .config import REPO_ROOT
from .httpclient import HttpClient, RateLimitConfig

CONCEPTS = REPO_ROOT / "protocol" / "search_strategies" / "concepts.yml"
STRATEGIES = CONCEPTS.parent
RAW = REPO_ROOT / "data" / "raw"
# Contact address for the OpenAlex/Crossref polite pools and Unpaywall. No default: every
# user of the pipeline sends their own address.
MAILTO = os.environ.get("AMLR_MAILTO", "").strip()
# Living updates (amlr.update) set this to the window start (YYYY-MM-DD); None = database inception.
# Each source uses its own entry date where it has one (arXiv submission, PubMed Entrez date,
# HAL deposit, Europe PMC first publication, ADS entry, Crossref index date); OpenAlex only
# filters on publication date, so it looks back PUBLICATION_LOOKBACK_DAYS further.
WINDOW: str | None = None
PUBLICATION_LOOKBACK_DAYS = 365


def window_note() -> str:
    return f"\nupdate_window_from: {WINDOW} (source-specific date filter, see amlr.search.WINDOW)" if WINDOW else ""


def _pub_since() -> str:
    from datetime import date, timedelta

    return (date.fromisoformat(WINDOW) - timedelta(PUBLICATION_LOOKBACK_DAYS)).isoformat()


def require_mailto() -> str:
    """The contact address, or a clear stop for the commands that must send one."""

    if not MAILTO:
        raise SystemExit("AMLR_MAILTO is not set: export AMLR_MAILTO=you@your-institution.org "
                         "(sent to OpenAlex, Crossref and Unpaywall as the contact address)")
    return MAILTO


class PoliteClient(HttpClient):
    """The vendored HttpClient never records the last request time, so it never throttles."""

    def _rate_limit(self) -> None:
        super()._rate_limit()
        self._last_request = time.monotonic()


def http(rps: float = 3.0, retries: int = 3) -> PoliteClient:
    return PoliteClient("amlr", MAILTO or "unset",
                        RateLimitConfig(requests_per_sec=rps, max_retries=retries, timeout_sec=90))


# arXiv asks API clients for one request every 3 s and answers bursts with 503.
ARXIV_RPS = 1 / 3


def load_concepts(path: Path = CONCEPTS) -> dict:
    with path.open(encoding="utf-8") as fh:
        return yaml.safe_load(fh)


@dataclass(frozen=True)
class Syntax:
    field: Callable[[str], str]  # wraps one rendered term with the source's field restriction
    wildcard_word: bool  # truncation supported on single words
    wildcard_phrase: bool  # truncation supported inside quoted phrases
    and_: str = "AND"
    or_: str = "OR"
    # The engine splits words at hyphens, so "resting-state fMRI" equals "resting state fMRI":
    # send one spelling only, which keeps long queries within the servers' URL limits.
    merge_hyphens: bool = False


def _term(t: str, s: Syntax) -> str:
    phrase = " " in t
    if t.endswith("*") and not (s.wildcard_phrase if phrase else s.wildcard_word):
        t = t.rstrip("*")
    return s.field(f'"{t}"' if phrase else t)


def _block(terms: list[str], s: Syntax) -> str:
    if s.merge_hyphens:
        seen: set[str] = set()
        terms = [t for t in terms if not (t.replace("-", " ").lower() in seen or seen.add(t.replace("-", " ").lower()))]
    return "(" + f" {s.or_} ".join(_term(t, s) for t in terms) + ")"


def methods(c: dict) -> list[str]:
    """The method block: deep-learning terms OR foundation-model terms."""

    return c["deep_learning"] + c["foundation_models"]


def render(c: dict, s: Syntax) -> str:
    # (RSFMRI OR (FMRI AND CONNECTIVITY) OR RS_DATASETS) AND (DEEP_LEARNING OR FOUNDATION_MODELS)
    # OR COMPOSITE_PHRASES
    population = (f"({_block(c['rsfmri'], s)} {s.or_} ({_block(c['fmri'], s)} {s.and_} {_block(c['connectivity'], s)})"
                  f" {s.or_} {_block(c['rs_datasets'], s)})")
    return f"({population} {s.and_} {_block(methods(c), s)}) {s.or_} {_block(c['composite_phrases'], s)}"


def render_arxiv(c: dict) -> list[str]:
    """The arXiv query as four sub-queries that together have the logic of render().

    The arXiv API answers the full query with HTTP 400: it is longer and more deeply nested than
    what the API accepts. Each sub-query stays below the size of the original review's working
    query (2,993 characters, nesting depth 3). Results are merged by arXiv ID at fetch.
    """

    s = SYNTAX["arxiv"]
    b = lambda terms: _block(terms, s)
    return [
        f"{b(c['rsfmri'])} {s.and_} {b(c['deep_learning'])}",
        f"({b(c['rsfmri'])} {s.and_} {b(c['foundation_models'])}) {s.or_} {b(c['composite_phrases'])}",
        f"{b(c['fmri'])} {s.and_} {b(c['connectivity'])} {s.and_} {b(methods(c))}",
        f"{b(c['rs_datasets'])} {s.and_} {b(methods(c))}",
    ]


SYNTAX = {
    # OpenAlex stems search terms and has no truncation operator.
    "openalex": Syntax(field=lambda t: t, wildcard_word=False, wildcard_phrase=False, merge_hyphens=True),
    "arxiv": Syntax(field=lambda t: f"(ti:{t} OR abs:{t})", wildcard_word=True, wildcard_phrase=False, merge_hyphens=True),
    "pubmed": Syntax(field=lambda t: f"{t}[tiab]", wildcard_word=True, wildcard_phrase=True),
    "hal": Syntax(field=lambda t: f"(title_t:{t} OR abstract_t:{t})", wildcard_word=True, wildcard_phrase=False,
                  merge_hyphens=True),
    "europepmc_biorxiv": Syntax(field=lambda t: f"(TITLE:{t} OR ABSTRACT:{t})", wildcard_word=True,
                                wildcard_phrase=False, merge_hyphens=True),
    # NASA ADS was dropped from the sources (PROTOCOL.md §4); ads_url() and count("ads") remain
    # for a later amendment.
}

# Europe PMC indexes both preprint servers; their own APIs have no keyword search.
PREPRINT_SERVERS = ("bioRxiv", "medRxiv")
PREPRINT_FILTER = "(" + " OR ".join(f'PUBLISHER:"{p}"' for p in PREPRINT_SERVERS) + ")"

def subsumed_dropped(terms: list[str]) -> list[str]:
    """Drop phrases implied by a single-word truncated term in the same block (e.g. robot* ⊇ "swarm robot*")."""

    stems = [t[:-1] for t in terms if t.endswith("*") and " " not in t and "-" not in t]
    keep = []
    for t in terms:
        words = t.replace("-", " ").rstrip("*").split()
        if len(words) > 1 and any(w.startswith(s) for s in stems for w in words):
            continue
        keep.append(t)
    return keep


IEEE_MAX_TERMS_PER_CLAUSE = 25
IEEE_MAX_WILDCARDS = 10


def render_ieee(c: dict) -> list[str]:
    """IEEE Xplore Command Search strings (Abstract field), within its 25-term / 10-wildcard limits.

    No wildcards are used: terms rely on IEEE's plural matching. Long blocks are split into
    OR-ed sub-clauses of ≤ 25 terms. Four queries together cover the logic of render():
    rs-fMRI AND deep learning; (rs-fMRI AND foundation models) OR composite phrases;
    fMRI AND connectivity AND methods; resting-state datasets AND methods.
    """

    def term(t: str, wild: bool) -> str:
        phrase = " " in t or "-" in t
        t = t if (wild and t.endswith("*") and not phrase) else t.rstrip("*")
        return f'"Abstract":"{t}"' if " " in t or "-" in t else f'"Abstract":{t}'

    def clause(terms: list[str], wild: bool) -> str:
        chunks = [terms[i:i + IEEE_MAX_TERMS_PER_CLAUSE] for i in range(0, len(terms), IEEE_MAX_TERMS_PER_CLAUSE)]
        parts = ["(" + " OR ".join(term(t, wild) for t in ch) + ")" for ch in chunks]
        return parts[0] if len(parts) == 1 else "(" + " OR ".join(parts) + ")"

    q1 = f"{clause(c['rsfmri'], False)} AND {clause(c['deep_learning'], False)}"
    q2 = (f"({clause(c['rsfmri'], False)} AND {clause(c['foundation_models'], False)}) OR "
          f"{clause(c['composite_phrases'], False)}")
    q3 = f"{clause(c['fmri'], False)} AND {clause(c['connectivity'], False)} AND {clause(methods(c), False)}"
    q4 = f"{clause(c['rs_datasets'], False)} AND {clause(methods(c), False)}"
    for q in (q1, q2, q3, q4):
        if q.count("*") > IEEE_MAX_WILDCARDS:
            raise ValueError(f"IEEE query has {q.count('*')} wildcards (limit {IEEE_MAX_WILDCARDS})")
    return [q1, q2, q3, q4]


ADS_TOKEN_FILE = Path.home() / ".config" / "amlr" / "ads_token"


def ads_token() -> str:
    """ADS_TOKEN env var, else `[ads].ads_token` in tdm_api.toml, else ~/.config/amlr/ads_token."""

    from .config import load_tdm_config

    tok = os.environ.get("ADS_TOKEN", "").strip()
    if not tok:
        try:
            tok = str((load_tdm_config().raw.get("ads") or {}).get("ads_token") or "").strip()
        except FileNotFoundError:
            tok = ""
    if not tok and ADS_TOKEN_FILE.exists():
        tok = ADS_TOKEN_FILE.read_text().strip()
    if not tok:
        raise RuntimeError("no ADS token: set ADS_TOKEN or [ads].ads_token in tdm_api.toml")
    return tok


def ads_url(q: str, *, rows: int = 0, start: int = 0) -> str:
    return "https://api.adsabs.harvard.edu/v1/search/query?" + urllib.parse.urlencode(
        {"q": f"({q}) entdate:[{WINDOW} TO *]" if WINDOW else q, "rows": rows, "start": start, "sort": "date desc",
         "fl": "bibcode,title,abstract,author,year,doi,pub,keyword,doctype,identifier"})


def _openalex_key() -> dict:
    key = os.environ.get("OPENALEX_API_KEY", "").strip()
    return {"api_key": key} if key else {}


def openalex_url(q: str, *, per_page: int = 1, cursor: str | None = None) -> str:
    flt = f"title_and_abstract.search:{q}" + (f",from_publication_date:{_pub_since()}" if WINDOW else "")
    params = {"filter": flt, "per-page": per_page}
    if cursor:
        params["cursor"] = cursor
    if MAILTO:
        params["mailto"] = MAILTO
    # Without a key, requests share one small daily budget per IP address (CI runners share IPs).
    if key := os.environ.get("OPENALEX_API_KEY", "").strip():
        params["api_key"] = key
    return "https://api.openalex.org/works?" + urllib.parse.urlencode(params)


def arxiv_url(q: str, *, start: int = 0, max_results: int = 1) -> str:
    return "https://export.arxiv.org/api/query?" + urllib.parse.urlencode(
        {"search_query": f"({q}) AND submittedDate:[{WINDOW.replace('-', '')}0000 TO 209912312359]" if WINDOW else q,
         "start": start, "max_results": max_results})


def pubmed_url(q: str, *, retmax: int = 0, retstart: int = 0) -> str:
    return "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?" + urllib.parse.urlencode(
        {"db": "pubmed", "term": q, "retmode": "json", "retmax": retmax, "retstart": retstart} | pubmed_window())


def pubmed_window() -> dict:
    return {"datetype": "edat", "mindate": WINDOW.replace("-", "/"), "maxdate": "3000"} if WINDOW else {}


def hal_url(q: str, *, rows: int = 0, start: int = 0) -> str:
    window = {"fq": f"submittedDate_tdate:[{WINDOW}T00:00:00Z TO NOW]"} if WINDOW else {}
    return "https://api.archives-ouvertes.fr/search/?" + urllib.parse.urlencode(
        window | {"q": q, "rows": rows, "start": start, "wt": "json",
         "fl": "docid,doiId_s,title_s,abstract_s,authFullName_s,producedDateY_i,journalTitle_s,keyword_s,uri_s,docType_s"})


def europepmc_url(q: str, *, page_size: int = 1, cursor: str = "*") -> str:
    full = f"({q}) AND {PREPRINT_FILTER}" + (f" AND (FIRST_PDATE:[{WINDOW} TO 3000-01-01])" if WINDOW else "")
    return "https://www.ebi.ac.uk/europepmc/webservices/rest/search?" + urllib.parse.urlencode(
        {"query": full, "format": "json", "pageSize": page_size, "cursorMark": cursor, "resultType": "core"})


def _atom_total(xml_text: str) -> int:
    ns = {"os": "http://a9.com/-/spec/opensearch/1.1/"}
    return int(ET.fromstring(xml_text).find("os:totalResults", ns).text)


def count(source: str, c: dict | None = None) -> dict:
    """One request per source: the hit count for the rendered query, plus the query itself."""

    c = c or load_concepts()
    run_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    if source == "arxiv":
        client, qs = http(ARXIV_RPS, retries=6), render_arxiv(c)
        n = sum(_atom_total(client.fetch_text(arxiv_url(q))) for q in qs)
        return {"source": source, "count": n, "query": "\n".join(qs), "run_at": run_at,
                "note": f"sum of {len(qs)} sub-queries; overlaps are removed at fetch"}
    q = render(c, SYNTAX[source])
    client = http(3.0)
    if source == "openalex":
        n = client.fetch_json(openalex_url(q))["meta"]["count"]
    elif source == "pubmed":
        n = int(client.fetch_json(pubmed_url(q))["esearchresult"]["count"])
    elif source == "hal":
        n = client.fetch_json(hal_url(q))["response"]["numFound"]
    elif source == "europepmc_biorxiv":
        n = client.fetch_json(europepmc_url(q))["hitCount"]
    elif source == "ads":
        n = client.fetch_json(ads_url(q), {"Authorization": f"Bearer {ads_token()}"})["response"]["numFound"]
    else:
        raise ValueError(source)
    return {"source": source, "count": n, "query": q, "run_at": run_at}


def _abstract_from_inverted(inv: dict | None) -> str | None:
    if not inv:
        return None
    pos = sorted((i, w) for w, idx in inv.items() for i in idx)
    return " ".join(w for _, w in pos)


_TOKEN = __import__("re").compile(r"[a-z0-9]+")


def _tokens(text: str) -> list[str]:
    return _TOKEN.findall(text.lower().replace("-", " "))


def _word_match(pattern: str, token: str) -> bool:
    # Truncation (*) is a prefix match; otherwise allow plural suffixes, approximating stemming.
    if pattern.endswith("*"):
        return token.startswith(pattern[:-1])
    return token in (pattern, pattern + "s", pattern + "es")


def _term_in(term: str, toks: list[str]) -> bool:
    words = _tokens(term.rstrip("*")) or []
    if term.endswith("*") and words:
        words[-1] += "*"
    n = len(words)
    return any(all(_word_match(w, toks[i + k]) for k, w in enumerate(words)) for i in range(len(toks) - n + 1))


def matches(c: dict, text: str) -> bool:
    """Local evaluation of the frozen Boolean logic, for sources without server-side Boolean search."""

    toks = _tokens(text)
    any_ = lambda block: any(_term_in(t, toks) for t in c[block])
    population = any_("rsfmri") or (any_("fmri") and any_("connectivity")) or any_("rs_datasets")
    return ((population and (any_("deep_learning") or any_("foundation_models")))
            or any_("composite_phrases"))


SEED_SET = STRATEGIES / "seed_set.yml"
_PUBMED_STOP = {"and", "the", "for", "with", "from", "using", "via", "its", "are", "into", "based"}


def pubmed_title_query(title: str, max_words: int = 12) -> str:
    """A PubMed title search for one paper: its significant words, each restricted to [ti]."""

    import re

    words = [w for w in re.findall(r"[A-Za-z0-9]+", title) if len(w) > 2 and w.lower() not in _PUBMED_STOP]
    return " AND ".join(f"{w}[ti]" for w in words[:max_words])


def validate_seed_set(path: Path = SEED_SET) -> list[dict]:
    """Known-item recall: is each seed paper retrieved by the OpenAlex, arXiv and PubMed queries?"""

    import re

    c = load_concepts()
    q_oa, q_pm, qs_ax = render(c, SYNTAX["openalex"]), render(c, SYNTAX["pubmed"]), render_arxiv(c)
    oa, ax, pm = http(5.0), http(ARXIV_RPS, retries=6), http(3.0)
    with path.open(encoding="utf-8") as fh:
        seed = yaml.safe_load(fh)["seed"]
    out = []
    for item in seed:
        title = item["title"]
        clean = re.sub(r"[,:;]", " ", title)
        hits = oa.fetch_json("https://api.openalex.org/works?" + urllib.parse.urlencode(
            {"filter": f"title.search:{clean}", "per-page": 3} | _openalex_key()))["results"]
        w = next((h for h in hits if (h.get("display_name") or "").lower()[:25] == title.lower()[:25]), None)
        row = {"title": title, "openalex_id": None, "has_abstract": None, "openalex": None, "arxiv": None,
               "pubmed": None}
        if w:
            wid = w["id"].rsplit("/", 1)[-1]
            row.update(openalex_id=wid, has_abstract=bool(w.get("abstract_inverted_index")))
            row["openalex"] = oa.fetch_json("https://api.openalex.org/works?" + urllib.parse.urlencode(
                {"filter": f"openalex:{wid},title_and_abstract.search:{q_oa}", "per-page": 1} | _openalex_key()))["meta"]["count"] > 0
        ti = 'ti:"' + re.sub(r'["]', "", clean) + '"'
        if _atom_total(ax.fetch_text(arxiv_url(ti))):
            row["arxiv"] = any(_atom_total(ax.fetch_text(arxiv_url(f"({ti}) AND ({q})"))) > 0 for q in qs_ax)
        ti_pm = pubmed_title_query(title)
        if ti_pm and int(pm.fetch_json(pubmed_url(ti_pm))["esearchresult"]["count"]):
            row["pubmed"] = int(pm.fetch_json(pubmed_url(f"({ti_pm}) AND ({q_pm})"))["esearchresult"]["count"]) > 0
        out.append(row)
    return out


def write_strategy(source: str, query: str, n: int, payload_sha: str | None, run_at: datetime) -> Path:
    p = STRATEGIES / f"{source}-{run_at.date().isoformat()}.txt"
    p.write_text(
        f"source: {source}\nrun_at_utc: {run_at.isoformat(timespec='seconds')}\n"
        f"amlr_version: {__version__}\nrecord_count: {n}\n"
        f"raw_payload_sha256: {payload_sha or 'n/a (count only)'}\n"
        f"concepts_sha256: {hashlib.sha256(CONCEPTS.read_bytes()).hexdigest()}\n\nquery:\n{query}\n",
        encoding="utf-8",
    )
    return p
