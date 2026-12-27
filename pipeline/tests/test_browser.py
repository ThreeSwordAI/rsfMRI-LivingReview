import json
from types import SimpleNamespace

from amlr.fulltext import browser as b
from amlr.fulltext.browser import CHALLENGE, pdf_url, plan
from amlr.storage import read_jsonl, write_jsonl


def test_plan_prefers_ieee_arnumber_then_doi_landing():
    assert plan({"source_ids": {"ieee": "8048084"}, "doi": "10.1109/x"}) == (
        "ieeexplore.ieee.org", "https://ieeexplore.ieee.org/document/8048084")
    assert plan({"doi": "10.1109/LRA.2020.1"}) == ("ieeexplore.ieee.org", "https://doi.org/10.1109/lra.2020.1")
    assert plan({"doi": "10.1126/science.abc"})[0] == "www.science.org"
    assert plan({"source_ids": {"ieee": "tdeadbeef"}}) is None  # title-hash ids have no landing page


def test_pdf_url_patterns_and_meta_fallback():
    assert pdf_url("ieeexplore.ieee.org", {}, "https://ieeexplore.ieee.org/document/123/", "") == \
        "https://ieeexplore.ieee.org/stampPDF/getPDF.jsp?tp=&arnumber=123"
    assert pdf_url("www.pnas.org", {"doi": "10.1073/pnas.1"}, "", "") == "https://www.pnas.org/doi/pdf/10.1073/pnas.1?download=true"
    html = '<meta name="citation_pdf_url" content="https://pub.example/a.pdf">'
    assert pdf_url("pub.example", {"doi": "10.9/x"}, "https://pub.example/a", html) == "https://pub.example/a.pdf"


def test_challenge_titles_are_detected():
    assert CHALLENGE.search("Just a moment...") and CHALLENGE.search("Are you a robot?")
    assert not CHALLENGE.search("Collective motion of robots | IEEE Xplore")



def test_pdf_url_unescapes_ampersands_and_resolves_relative_links():
    sd = '<meta name="citation_pdf_url" content="https://www.sciencedirect.com/science/article/pii/S1/pdfft?md5=ab&amp;pid=1-s2.0-S1-main.pdf">'
    assert b.pdf_url("www.sciencedirect.com", {"doi": "10.1016/x"}, "https://www.sciencedirect.com/science/article/pii/S1", sd) \
        == "https://www.sciencedirect.com/science/article/pii/S1/pdfft?md5=ab&pid=1-s2.0-S1-main.pdf"
    rel = '<meta name="citation_pdf_url" content="/en/download/article-file/2074520">'
    assert b.pdf_url("10.21597", {"doi": "10.21597/x"}, "https://dergipark.org.tr/en/pub/x/issue/1/2", rel) \
        == "https://dergipark.org.tr/en/download/article-file/2074520"
    js = '<meta name="citation_pdf_url" content="javascript:void(0)">'
    assert b.pdf_url("10.5555", {"doi": "10.5555/x"}, "https://a.org/p", js) is None


class TargetClosedError(Exception):
    pass


def _fake_browser(fail_on: str, exc: BaseException, window_open: bool = True):
    class Fake:
        note, page_text = None, ""

        def __init__(self, headless=False):
            pass

        def alive(self):
            return window_open

        def __enter__(self):
            return self

        def __exit__(self, *e):
            return False

        def _space(self, host):
            pass

        def open(self, url, wait_for_human_s=0, want_meta=False):
            if url.endswith(fail_on):
                raise exc
            return url, "<html></html>"  # no PDF link: not retrieved

        def pdf(self, url, referer=""):
            return None

    return Fake


def _setup(tmp_path, monkeypatch, fail_on, exc, window_open=True):
    corpus, ledger = tmp_path / "corpus.jsonl", tmp_path / "ledger.jsonl"
    write_jsonl(corpus, [{"id": i, "phase": "fulltext_sought", "doi": f"10.5555/{i}"} for i in ("a", "b", "c")])
    applied = []
    monkeypatch.setattr(b, "LEDGER", ledger)
    monkeypatch.setattr(b, "apply", lambda c: applied.append(c) or 0)
    monkeypatch.setattr(b, "Browser", _fake_browser(fail_on, exc, window_open))
    return corpus, ledger, applied


def test_ctrl_c_keeps_finished_records_and_updates_the_corpus(tmp_path, monkeypatch, capsys):
    corpus, ledger, applied = _setup(tmp_path, monkeypatch, "/b", KeyboardInterrupt())
    out = b.run(corpus)
    rows = read_jsonl(ledger)
    assert [r["record_id"] for r in rows] == ["a"] and rows[0]["note"].startswith("no PDF link on the page")
    assert applied == [corpus] and out["stopped"].startswith("Ctrl+C")
    assert "1/3  10.5555  no PDF: no PDF link on the page" in capsys.readouterr().out


def test_closing_the_window_ends_the_run_without_marking_records(tmp_path, monkeypatch):
    closed = TargetClosedError("Target page, context or browser has been closed")
    corpus, ledger, applied = _setup(tmp_path, monkeypatch, "/b", closed, window_open=False)
    out = b.run(corpus)
    assert [r["record_id"] for r in read_jsonl(ledger)] == ["a"]  # b and c stay for the next run
    assert applied == [corpus] and "window was closed" in out["stopped"]


def test_closing_one_tab_does_not_end_the_run(tmp_path, monkeypatch):
    closed = TargetClosedError("Target page, context or browser has been closed")
    corpus, ledger, applied = _setup(tmp_path, monkeypatch, "/b", closed, window_open=True)
    out = b.run(corpus)
    rows = {r["record_id"]: r for r in read_jsonl(ledger)}
    assert set(rows) == {"a", "b", "c"} and rows["b"]["inconclusive"] == ["browser"]
    assert "stopped" not in out


def test_page_error_is_inconclusive_and_the_run_goes_on(tmp_path, monkeypatch, capsys):
    corpus, ledger, applied = _setup(tmp_path, monkeypatch, "/b", TimeoutError("page timeout"))
    out = b.run(corpus)
    assert "2/3  10.5555  page error (TimeoutError: page timeout); tried again next run" in capsys.readouterr().out
    rows = {r["record_id"]: r for r in read_jsonl(ledger)}
    assert set(rows) == {"a", "b", "c"} and rows["b"]["inconclusive"] == ["browser"]
    assert "browser" not in rows["b"]["tried"] and "browser" in rows["c"]["tried"]
    assert out["attempted"] == 3 and out["by_outcome"] == {"not_retrieved": 2, "error": 1}


def test_chrome_is_set_to_save_pdfs_and_other_settings_survive(tmp_path):
    prefs = tmp_path / "Default" / "Preferences"
    b.prefer_pdf_downloads(tmp_path)  # fresh profile
    assert json.loads(prefs.read_text())["plugins"]["always_open_pdf_externally"] is True
    prefs.write_text(json.dumps({"plugins": {"x": 1}, "profile": {"name": "amlr"}}))
    b.prefer_pdf_downloads(tmp_path)
    data = json.loads(prefs.read_text())
    assert data["plugins"] == {"x": 1, "always_open_pdf_externally": True} and data["profile"] == {"name": "amlr"}
    prefs.write_text("not json")
    b.prefer_pdf_downloads(tmp_path)
    assert json.loads(prefs.read_text())["download"]["prompt_for_download"] is False


def test_retry_failed_brings_back_records_the_browser_found_no_pdf_for(tmp_path, monkeypatch):
    corpus, ledger = tmp_path / "corpus.jsonl", tmp_path / "ledger.jsonl"
    write_jsonl(corpus, [{"id": i, "phase": "fulltext_sought", "doi": f"10.1007/{i}"} for i in ("a", "b")])
    write_jsonl(ledger, [{"record_id": "a", "status": "not_retrieved", "tried": ["browser", "unpaywall"]},
                         {"record_id": "b", "status": "not_retrieved", "tried": ["unpaywall"]}])
    monkeypatch.setattr(b, "LEDGER", ledger)
    assert [r["id"] for r in b.candidates(corpus)] == ["b"]
    assert [r["id"] for r in b.candidates(corpus, retry_failed=True)] == ["a", "b"]


class _Response:
    def __init__(self, status, ctype):
        self.status, self.headers = status, {"content-type": ctype}


class _Download:
    def __init__(self, path):
        self._path = path

    def path(self):
        return str(self._path)


class _Page:
    """Just enough of a Playwright page for Browser.open and Browser._download."""

    def __init__(self, title="Article", download=None, close_after_waits=None, contents=None, text="", status=403):
        self._title, self._download, self._close_after, self._status = title, download, close_after_waits, status
        self._closed, self._waits, self._handlers, self.url = False, 0, [], ""
        self._contents, self._text = contents or ["<html></html>"], text

    def inner_text(self, selector):
        return self._text

    def on(self, event, handler):
        self._handlers.append(handler)

    def goto(self, url, **kw):
        self.url = url
        if self._download:
            for h in self._handlers:
                h(_Download(self._download))
            raise RuntimeError("Page.goto: Download is starting")
        return _Response(self._status, "text/html; charset=utf-8")

    def wait_for_timeout(self, ms):
        self._waits += 1
        if self._close_after is not None and self._waits > self._close_after:
            self._closed = True
            raise TargetClosedError("Target page, context or browser has been closed")

    def is_closed(self):
        return self._closed

    def title(self):
        if self._closed:
            raise TargetClosedError("closed")
        return self._title

    def content(self):
        return self._contents[min(self._waits, len(self._contents) - 1)]

    def bring_to_front(self):
        pass

    def close(self):
        self._closed = True


class _Ctx:
    def __init__(self, page):
        self._page = page

    def new_page(self):
        return self._page

    def cookies(self):
        return []


def test_a_pdf_link_is_saved_as_a_download(tmp_path):
    pdf = tmp_path / "dl.pdf"
    pdf.write_bytes(b"%PDF-1.7\n" + b"0" * 20_000)
    br = b.Browser()
    br._ctx = _Ctx(_Page(download=pdf))
    assert br._download("https://link.springer.com/content/pdf/10.1007/x.pdf").startswith(b"%PDF-")


def test_closing_a_bot_check_tab_skips_the_publisher(capsys):
    br = b.Browser()
    br._ctx = _Ctx(_Page(title="Just a moment...", close_after_waits=1))
    try:
        br.open("https://papers.ssrn.com/x", wait_for_human_s=300)
    except b.Challenged as e:
        assert "tab closed" in str(e)
    else:
        raise AssertionError("expected Challenged")
    assert "close that tab to skip" in capsys.readouterr().out


def test_a_refused_pdf_link_is_explained(tmp_path):
    br = b.Browser()
    br._ctx = _Ctx(_Page(title="Access Denied"))
    br._ctx.request = None  # the direct request then fails too
    assert br.pdf("https://link.springer.com/content/pdf/10.1007/x.pdf") is None
    assert br.note.startswith('PDF link gave 403 text/html at link.springer.com "Access Denied"')
    assert "direct request" in br.note


def test_wiley_reader_links_become_file_links():
    html = '<meta name="citation_pdf_url" content="https://onlinelibrary.wiley.com/doi/pdf/10.1155/2020/1903734">'
    assert b.pdf_url("10.1155", {"doi": "10.1155/2020/1903734"}, "https://onlinelibrary.wiley.com/doi/10.1155/2020/1903734", html) \
        == "https://onlinelibrary.wiley.com/doi/pdfdirect/10.1155/2020/1903734?download=true"


def test_only_accepts_dois_and_record_ids(tmp_path, monkeypatch):
    corpus, ledger = tmp_path / "corpus.jsonl", tmp_path / "ledger.jsonl"
    write_jsonl(corpus, [{"id": "doi:10.1007/A", "phase": "fulltext_sought", "doi": "10.1007/A"},
                         {"id": "doi:10.1186/b", "phase": "fulltext_sought", "doi": "10.1186/b"}])
    write_jsonl(ledger, [])
    monkeypatch.setattr(b, "LEDGER", ledger)
    assert [r["id"] for r in b.candidates(corpus, only=["10.1007/a"])] == ["doi:10.1007/A"]
    assert [r["id"] for r in b.candidates(corpus, only=["doi:10.1186/b"])] == ["doi:10.1186/b"]


def test_an_interstitial_gets_time_to_hand_over_to_the_article():
    article = '<html><head><meta name="citation_pdf_url" content="https://link.springer.com/content/pdf/x.pdf"></head></html>'
    br = b.Browser()
    br._ctx = _Ctx(_Page(title="Springer Nature", contents=["<html>wait</html>"] * 3 + [article], text="One moment"))
    final, html = br.open("https://doi.org/10.1007/x", want_meta=True)
    assert "citation_pdf_url" in html and br.page_text == ""


def test_a_page_that_never_shows_a_pdf_link_is_described(monkeypatch):
    monkeypatch.setattr(b, "SETTLE_S", 0.01)
    br = b.Browser()
    br._ctx = _Ctx(_Page(title="Springer Nature", text="  We need to   check that you are not a robot  "))
    br.open("https://doi.org/10.1007/x", want_meta=True)
    assert br.page_text == "We need to check that you are not a robot"


def test_a_503_page_means_try_later_not_tried(tmp_path, monkeypatch, capsys):
    br = b.Browser()
    br._ctx = _Ctx(_Page(title="Springer Nature", status=503))
    try:
        br.open("https://doi.org/10.1007/x", want_meta=True)
    except b.Unavailable as e:
        assert "HTTP 503" in str(e)
    else:
        raise AssertionError("expected Unavailable")
    corpus, ledger, applied = _setup(tmp_path, monkeypatch, "/b", b.Unavailable("HTTP 503 at link.springer.com"))
    out = b.run(corpus)
    rows = {r["record_id"]: r for r in read_jsonl(ledger)}
    assert rows["b"]["inconclusive"] == ["browser"] and "browser" not in rows["b"]["tried"]
    assert set(rows) == {"a", "b"} and out["by_outcome"]["deferred"] == 1 and out["skipped_hosts"] == ["10.5555"]
    assert "site unavailable (HTTP 503 at link.springer.com)" in capsys.readouterr().out


def test_a_503_on_the_pdf_link_is_not_a_missing_pdf():
    br = b.Browser()
    br._ctx = _Ctx(_Page(status=503))
    try:
        br.pdf("https://link.springer.com/content/pdf/x.pdf")
    except b.Unavailable:
        pass
    else:
        raise AssertionError("expected Unavailable")


class _BrokenDownload:
    def path(self):
        raise RuntimeError("download failed")


class _DroppedPage(_Page):
    def goto(self, url, **kw):
        for h in self._handlers:
            h(_BrokenDownload())
        raise RuntimeError("Page.goto: Download is starting")


class _Request:
    def __init__(self, exc=None, status=403):
        self._exc, self._status = exc, status

    def get(self, url, **kw):
        if self._exc:
            raise self._exc
        return SimpleNamespace(ok=False, status=self._status, headers={"content-type": "text/html"}, body=lambda: b"")


def test_no_answer_from_either_attempt_is_retried_later_not_a_missing_pdf():
    br = b.Browser()
    br._ctx = _Ctx(_DroppedPage())
    br._ctx.request = _Request(exc=TimeoutError("30 s"))
    try:
        br.pdf("https://ieeexplore.ieee.org/stampPDF/getPDF.jsp?tp=&arnumber=1")
    except RuntimeError as e:
        assert str(e) == "PDF link: RuntimeError (download failed); direct request TimeoutError"
    else:
        raise AssertionError("expected RuntimeError")


def test_a_real_answer_from_the_direct_request_is_a_missing_pdf():
    br = b.Browser()
    br._ctx = _Ctx(_DroppedPage())
    br._ctx.request = _Request(status=403)
    assert br.pdf("https://ieeexplore.ieee.org/stampPDF/getPDF.jsp?tp=&arnumber=1") is None
    assert br.note == "PDF link: RuntimeError (download failed); direct request 403 text/html"
