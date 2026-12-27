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


def _fake_browser(fail_on: str, exc: BaseException):
    class Fake:
        def __init__(self, headless=False):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *e):
            return False

        def _space(self, host):
            pass

        def open(self, url, wait_for_human_s=0):
            if url.endswith(fail_on):
                raise exc
            return url, "<html></html>"  # no PDF link: not retrieved

        def pdf(self, url, referer=""):
            return None

    return Fake


def _setup(tmp_path, monkeypatch, fail_on, exc):
    corpus, ledger = tmp_path / "corpus.jsonl", tmp_path / "ledger.jsonl"
    write_jsonl(corpus, [{"id": i, "phase": "fulltext_sought", "doi": f"10.5555/{i}"} for i in ("a", "b", "c")])
    applied = []
    monkeypatch.setattr(b, "LEDGER", ledger)
    monkeypatch.setattr(b, "apply", lambda c: applied.append(c) or 0)
    monkeypatch.setattr(b, "Browser", _fake_browser(fail_on, exc))
    return corpus, ledger, applied


def test_ctrl_c_keeps_finished_records_and_updates_the_corpus(tmp_path, monkeypatch, capsys):
    corpus, ledger, applied = _setup(tmp_path, monkeypatch, "/b", KeyboardInterrupt())
    out = b.run(corpus)
    assert [r["record_id"] for r in read_jsonl(ledger)] == ["a"]
    assert applied == [corpus] and out["stopped"].startswith("Ctrl+C")
    assert "1/3  10.5555  no PDF" in capsys.readouterr().out


def test_closing_the_window_ends_the_run_without_marking_records(tmp_path, monkeypatch):
    corpus, ledger, applied = _setup(tmp_path, monkeypatch, "/b", TargetClosedError("Target page, context or browser has been closed"))
    out = b.run(corpus)
    assert [r["record_id"] for r in read_jsonl(ledger)] == ["a"]  # b and c stay for the next run
    assert applied == [corpus] and "window was closed" in out["stopped"]


def test_page_error_is_inconclusive_and_the_run_goes_on(tmp_path, monkeypatch):
    corpus, ledger, applied = _setup(tmp_path, monkeypatch, "/b", TimeoutError("page timeout"))
    out = b.run(corpus)
    rows = {r["record_id"]: r for r in read_jsonl(ledger)}
    assert set(rows) == {"a", "b", "c"} and rows["b"]["inconclusive"] == ["browser"]
    assert "browser" not in rows["b"]["tried"] and "browser" in rows["c"]["tried"]
    assert out["attempted"] == 3 and out["by_outcome"] == {"not_retrieved": 2, "error": 1}
