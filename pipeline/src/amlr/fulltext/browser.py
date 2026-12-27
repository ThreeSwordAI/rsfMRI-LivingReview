"""Tier 3: real-browser retrieval through FAU institutional access (VPN IP entitlement).

A visible Chrome (Playwright `channel="chrome"`, its own profile under ~/.amlr) loads the
publisher pages as a person would: no user-agent override and no stealth plugins. A publisher
that answers with a CAPTCHA or bot challenge is skipped for the rest of the run; nothing
attempts to get past it. Requests are spaced per host and capped per run so that the
institution's access is not flagged for systematic downloading.
"""

from __future__ import annotations

import hashlib
import json
import re
import time
import urllib.parse
from collections import Counter
from datetime import datetime, timezone
from html import unescape
from pathlib import Path
from typing import Iterator

from ..config import REPO_ROOT
from ..schema import PrismaPhase
from ..storage import read_jsonl
from .dispatch import LEDGER, PDF_DIR, apply, extract_text, is_pdf, pdf_pages, slug

PROFILE = Path.home() / ".amlr" / "browser_profile"
CHALLENGE = re.compile(r"captcha|are you a robot|verify you are human|just a moment\.\.\.|unusual traffic|"
                       r"access denied|request unsuccessful|cf-chl|bot detection", re.IGNORECASE)
SPACING_S = {"ieeexplore.ieee.org": 25.0}
DEFAULT_SPACING_S = 15.0
CAP_PER_HOST = 40
SETTLE_S = 15.0  # a short page without a PDF link may hand over to the article by itself
DERIVED_PDF_HOSTS = {"ieeexplore.ieee.org", "www.science.org", "www.pnas.org", "iopscience.iop.org"}
ROUTE = "browser"


class Challenged(RuntimeError):
    pass


class Unavailable(RuntimeError):
    """The site answered 429 or 5xx (an outage or a block), which says nothing about the paper."""


def _status(resp) -> int:
    try:
        return int(resp.status) if resp is not None else 0
    except Exception:
        return 0


def _down(status: int) -> bool:
    return status == 429 or status >= 500


def prefer_pdf_downloads(profile: Path) -> None:
    """Set Chrome to save PDFs instead of showing them in its viewer.

    A PDF opened in Chrome's viewer fires no download event, so the PDF link of a publisher that
    refuses direct requests (Springer Nature, including open-access BMC and Scientific Reports)
    came back empty. With this preference the link is saved as a download, as for a person who
    has set Chrome to "Download PDFs".
    """

    prefs = profile / "Default" / "Preferences"
    try:
        data = json.loads(prefs.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    if not isinstance(data, dict):
        data = {}
    data.setdefault("plugins", {})["always_open_pdf_externally"] = True
    data.setdefault("download", {})["prompt_for_download"] = False
    prefs.parent.mkdir(parents=True, exist_ok=True)
    prefs.write_text(json.dumps(data), encoding="utf-8")


class Browser:
    def __init__(self, headless: bool = False, channel: str | None = "chrome") -> None:
        self.headless = headless
        self.channel = channel
        self._pw = self._ctx = None
        self._last: dict[str, float] = {}
        self.note: str | None = None  # why the last PDF did not come, for the ledger and the screen
        self.page_text = ""  # opening words of the last page that had no PDF link
        self.no_answer = False  # the last PDF link gave no answer at all (timeout, dropped download)

    def __enter__(self) -> "Browser":
        from playwright.sync_api import sync_playwright

        PROFILE.mkdir(parents=True, exist_ok=True)
        prefer_pdf_downloads(PROFILE)
        self._pw = sync_playwright().start()
        self._ctx = self._pw.chromium.launch_persistent_context(
            user_data_dir=str(PROFILE), channel=self.channel, headless=self.headless, accept_downloads=True)
        return self

    def alive(self) -> bool:
        """False once the Chrome window has been closed."""

        try:
            self._ctx.cookies()
            return True
        except Exception:
            return False

    def __exit__(self, *exc) -> None:
        for close in (self._ctx and self._ctx.close, self._pw and self._pw.stop):
            try:
                if close:
                    close()
            except Exception:  # the window was closed by hand, or Ctrl+C already ended the driver
                pass

    def _space(self, host: str) -> None:
        wait = self._last.get(host, 0) + SPACING_S.get(host, DEFAULT_SPACING_S) - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        self._last[host] = time.monotonic()

    @staticmethod
    def _challenged(page) -> bool:
        try:
            html, title = page.content(), page.title()
        except Exception:
            return False
        return bool(CHALLENGE.search(title or "")) or "challenge-platform" in html or "perfdrive.com" in page.url

    @staticmethod
    def _text(page) -> str:
        try:
            return " ".join(page.inner_text("body").split())
        except Exception:
            return ""

    def open(self, url: str, wait_for_human_s: int = 0, want_meta: bool = False) -> tuple[str, str]:
        """Load a page; return (final URL, HTML).

        On a bot check: with `wait_for_human_s` > 0 the page is brought to the front and left open
        for the person at the screen to solve it; the run resumes once the publisher page loads.
        Otherwise, or if it is not solved in time, raises Challenged.
        """

        page = self._ctx.new_page()
        try:
            resp = page.goto(url, wait_until="domcontentloaded", timeout=60_000)
            page.wait_for_timeout(2000)
            if not self._challenged(page) and _down(_status(resp)):
                raise Unavailable(f"HTTP {_status(resp)} at {urllib.parse.urlparse(page.url).netloc}")
            if self._challenged(page):
                if not wait_for_human_s:
                    raise Challenged(page.url)
                where = page.url
                page.bring_to_front()
                print(f"[waiting for you] bot check at {where[:80]} — solve it in the Chrome window, or close "
                      f"that tab to skip this publisher for now (up to {wait_for_human_s // 60} min)", flush=True)
                deadline = time.monotonic() + wait_for_human_s
                while not page.is_closed() and self._challenged(page) and time.monotonic() < deadline:
                    try:
                        page.wait_for_timeout(3000)
                    except Exception:
                        break  # the tab or the window was closed
                if page.is_closed():
                    raise Challenged(f"{where} (tab closed)")
                if self._challenged(page):
                    raise Challenged(where)
                page.wait_for_timeout(2000)
                print(f"[resumed] {page.url[:80]}", flush=True)
            html = page.content()
            self.page_text = ""
            if want_meta and not _META.search(html) and len(self._text(page)) < 2500:
                deadline = time.monotonic() + SETTLE_S
                while time.monotonic() < deadline and not page.is_closed() and not _META.search(html):
                    page.wait_for_timeout(1000)
                    html = page.content()
                if not _META.search(html):
                    self.page_text = self._text(page)[:160]
            return page.url, html
        finally:
            try:
                page.close()
            except Exception:
                pass

    def pdf(self, url: str, referer: str = "") -> bytes | None:
        """Open the PDF link as a person would, saving the download; else ask for it directly."""

        self.note, self.no_answer = None, False
        data = self._download(url, referer)
        if data:
            return data
        download_unanswered = self.no_answer
        headers = {"Accept": "application/pdf"} | ({"Referer": referer} if referer else {})
        try:
            resp = self._ctx.request.get(url, headers=headers, timeout=30_000)
            body = resp.body() if resp.ok else b""
            if is_pdf(body):
                self.note = None
                return body
            self._add_note(f"direct request {resp.status} {_ctype(resp)}")
        except Exception as e:
            self._add_note(f"direct request {type(e).__name__}")
            if download_unanswered:
                # Neither attempt got an answer (a timeout, a dropped download): not a missing PDF.
                raise RuntimeError(self.note) from None
        return None

    def _add_note(self, text: str) -> None:
        self.note = f"{self.note}; {text}" if self.note else text

    def _download(self, url: str, referer: str = "") -> bytes | None:
        page = self._ctx.new_page()
        got: list = []
        page.on("download", lambda d: got.append(d))
        try:
            resp, nav_error = None, None
            try:
                resp = page.goto(url, timeout=60_000, referer=referer or None)
                wait = 5.0  # a page, not a file: give a script-started download a moment
            except Exception as e:
                if "closed" in str(e):
                    raise
                if "Download is starting" not in str(e):
                    nav_error = type(e).__name__  # a timeout or network error, not a download
                wait = 20.0  # "Download is starting" aborts the navigation
            deadline = time.monotonic() + wait
            while not got and time.monotonic() < deadline:
                page.wait_for_timeout(250)
            if not got and _down(_status(resp)):
                raise Unavailable(f"PDF link gave HTTP {_status(resp)} at {urllib.parse.urlparse(page.url).netloc}")
            if not got and resp is None and nav_error:
                self.note, self.no_answer = f"PDF link: {nav_error}", True
                return None
            if not got:
                self.note = "PDF link: no download"
                if resp is not None:
                    try:
                        title = page.title()[:50]
                    except Exception:
                        title = ""
                    shown = " (shown in the viewer, not saved)" if _ctype(resp) == "application/pdf" else ""
                    self.note = (f"PDF link gave {resp.status} {_ctype(resp)} at {urllib.parse.urlparse(page.url).netloc}"
                                 + (f' "{title}"' if title else "") + shown)
                return None
            data = Path(got[0].path()).read_bytes()
            if not is_pdf(data):
                self.note = f"download was not a PDF ({len(data)} bytes)"
                return None
            return data
        except Unavailable:
            raise
        except Exception as e:
            if "has been closed" in str(e) and not self.alive():
                raise
            self.note, self.no_answer = f"PDF link: {type(e).__name__} ({str(e)[:60]})", True  # e.g. a dropped download
            return None
        finally:
            try:
                page.close()
            except Exception:
                pass


_META = re.compile(r'<meta[^>]+name=["\']citation_pdf_url["\'][^>]+content=["\']([^"\']+)'
                   r'|<meta[^>]+content=["\']([^"\']+)["\'][^>]+name=["\']citation_pdf_url', re.I)


def plan(record: dict) -> tuple[str, str] | None:
    """(publisher host, entry URL) for a record, or None if there is nothing to open."""

    doi = (record.get("doi") or "").lower()
    arnumber = (record.get("source_ids") or {}).get("ieee")
    if arnumber and str(arnumber).isdigit():
        return "ieeexplore.ieee.org", f"https://ieeexplore.ieee.org/document/{arnumber}"
    if doi:
        host = {"10.1109": "ieeexplore.ieee.org", "10.1126": "www.science.org", "10.1073": "www.pnas.org",
                "10.1088": "iopscience.iop.org", "10.1016": "www.sciencedirect.com"}.get(doi.split("/")[0], doi.split("/")[0])
        return host, f"https://doi.org/{doi}"
    return None


def pdf_url(host: str, record: dict, final_url: str, html: str) -> str | None:
    doi = (record.get("doi") or "").lower()
    if host == "ieeexplore.ieee.org":
        m = re.search(r"/document/(\d+)", final_url) or re.search(r"arnumber=(\d+)", final_url)
        return f"https://ieeexplore.ieee.org/stampPDF/getPDF.jsp?tp=&arnumber={m.group(1)}" if m else None
    if host == "www.science.org" and doi:
        return f"https://www.science.org/doi/pdf/{doi}?download=true"
    if host == "www.pnas.org" and doi:
        return f"https://www.pnas.org/doi/pdf/{doi}?download=true"
    if host == "iopscience.iop.org" and doi:
        return f"https://iopscience.iop.org/article/{doi}/pdf"
    m = _META.search(html)
    if not m:
        return None
    # The page's HTML escapes "&" as "&amp;" (ScienceDirect, SSRN), and some links are relative.
    url = urllib.parse.urljoin(final_url, unescape(m.group(1) or m.group(2)))
    u = urllib.parse.urlparse(url)
    if u.scheme not in ("http", "https"):
        return None
    if u.netloc.endswith("onlinelibrary.wiley.com") and re.match(r"/doi/e?pdf/", u.path):
        # Wiley's /doi/pdf/ is a reader page; /doi/pdfdirect/ is the file (Hindawi and IET live there too).
        url = urllib.parse.urlunparse(u._replace(path=re.sub(r"^/doi/e?pdf/", "/doi/pdfdirect/", u.path),
                                                 query="download=true"))
    return url


def _ctype(resp) -> str:
    try:
        return (resp.headers.get("content-type") or "?").split(";")[0].strip()
    except Exception:
        return "?"


def _title(html: str) -> str:
    m = re.search(r"<title[^>]*>([^<]*)</title>", html, re.I)
    return unescape(m.group(1)).strip()[:50] if m else ""


def _window_closed(e: Exception) -> bool:
    return type(e).__name__ == "TargetClosedError" or "has been closed" in str(e)


_SHOWN = {"challenged": "bot check not solved; this host waits for the next run",
          "unavailable": "site unavailable; this host waits for the next run",
          "error": "page error; tried again next run", "not_retrieved": "no PDF"}


def candidates(corpus: Path, publisher: str | None = None, exclude: str | None = None,
               only: list[str] | None = None, retry_failed: bool = False) -> list[dict]:
    latest = {r["record_id"]: r for r in read_jsonl(LEDGER)}
    wanted = {o.strip().lower() for o in only} if only is not None else None
    out = []
    for r in read_jsonl(corpus):
        a = latest.get(r["id"])
        if wanted is not None:  # explicit retry of named records (ids or DOIs), even if the browser route was tried
            if r["id"].lower() not in wanted and (r.get("doi") or "").lower() not in wanted:
                continue
        elif r.get("phase") != PrismaPhase.fulltext_sought.value or (a and a["status"] == "retrieved"):
            continue
        elif a and ROUTE in a.get("tried", []) and not retry_failed:
            continue
        p = plan(r)
        if p and (publisher is None or publisher in p[0]) and (exclude is None or exclude not in p[0]):
            out.append(r)
    return out


def run(corpus: Path, *, limit: int | None = None, publisher: str | None = None, exclude: str | None = None,
        dry_run: bool = False, headless: bool = False, wait_for_human_s: int = 300, only: list[str] | None = None,
        retry_failed: bool = False) -> dict:
    # Publishers other than IEEE first: those are the ones that show bot checks, best handled
    # while the person who can solve them is at the screen.
    todo = sorted(candidates(corpus, publisher, exclude, only, retry_failed), key=lambda r: plan(r)[0] == "ieeexplore.ieee.org")[: limit or None]
    if dry_run:
        return {"would_try": len(todo), "by_host": dict(Counter(plan(r)[0] for r in todo).most_common())}
    latest = {r["record_id"]: r for r in read_jsonl(LEDGER)}
    stats: Counter[str] = Counter()
    per_host: Counter[str] = Counter()
    blocked: set[str] = set()
    stopped = None
    try:
        with Browser(headless=headless) as br, LEDGER.open("a", encoding="utf-8") as fh:
            for i, r in enumerate(todo, 1):
                host, entry = plan(r)
                if host in blocked or per_host[host] >= CAP_PER_HOST:
                    stats["deferred"] += 1
                    continue
                per_host[host] += 1
                prior = latest.get(r["id"], {})
                row = {"record_id": r["id"], "doi": r.get("doi"), "tier": 3, "route": None,
                       "tried": sorted(set(prior.get("tried", [])) | {ROUTE}),
                       "at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "status": "not_retrieved"}
                try:
                    br._space(host)
                    final, html = br.open(entry, wait_for_human_s, want_meta=host not in DERIVED_PDF_HOSTS)
                    url = pdf_url(host, r, final, html)
                    data = br.pdf(url, referer=final) if url else None
                    if not data:
                        row["note"] = br.note if url else \
                            f'no PDF link on the page at {urllib.parse.urlparse(final).netloc} "{_title(html)}"' + \
                            (f": {br.page_text}" if br.page_text else "")
                    elif pdf_pages(data) <= 1:
                        row["note"] = "a one-page file (cover sheet or preview), not kept"
                    if data and pdf_pages(data) > 1:
                        PDF_DIR.mkdir(parents=True, exist_ok=True)
                        path = PDF_DIR / f"{slug(r)}.pdf"
                        path.write_bytes(data)
                        text = extract_text(path, r)
                        row |= {"status": "retrieved", "route": f"{ROUTE}:{host}", "pdf": str(path.relative_to(REPO_ROOT)),
                                "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
                                "text": str(text.relative_to(REPO_ROOT)) if text else None}
                except Unavailable as e:
                    blocked.add(host)
                    row["tried"].remove(ROUTE)  # an outage or a block: try again in a later run
                    row["inconclusive"] = [ROUTE]
                    row["unavailable"] = str(e)
                except Challenged as e:
                    blocked.add(host)
                    row["tried"].remove(ROUTE)  # not a real attempt: retry once the challenge is resolved
                    row["inconclusive"] = [ROUTE]
                    row["challenge"] = str(e)
                except Exception as e:  # page timeouts, navigation errors: this record only, not the run
                    if _window_closed(e) and not br.alive():
                        stopped = "the Chrome window was closed"
                        break  # this record was not really tried; the next run takes it again
                    row["tried"].remove(ROUTE)
                    row["inconclusive"] = [ROUTE]
                    row["error"] = f"{type(e).__name__}: {e}"[:300]
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
                fh.flush()
                outcome = ("challenged" if "challenge" in row else "unavailable" if "unavailable" in row
                           else "error" if "error" in row else row["route"] or "not_retrieved")
                stats[outcome] += 1
                shown = "retrieved" if row["route"] else _SHOWN[outcome]
                if outcome == "not_retrieved" and row.get("note"):
                    shown += f": {row['note']}"
                elif outcome == "error":
                    shown = f"page error ({row['error'][:70]}); tried again next run"
                elif outcome == "unavailable":
                    shown = f"site unavailable ({row['unavailable'][:60]}); this host waits for the next run"
                print(f"{i}/{len(todo)}  {host}  {shown}", flush=True)
    except KeyboardInterrupt:
        stopped = "Ctrl+C"
    finally:
        apply(corpus)
    out = {"attempted": sum(stats.values()) - stats["deferred"], "by_outcome": dict(stats),
           "skipped_hosts": sorted(blocked)}
    if stats["deferred"]:
        out["next_run"] = f"{stats['deferred']} records wait for the next run (at most {CAP_PER_HOST} per host per run)"
    if stopped:
        out["stopped"] = f"{stopped}; every record finished before that is saved"
    return out
