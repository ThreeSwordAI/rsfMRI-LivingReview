"""Crossref and OpenAlex fetches survive dropped connections and resume after a crash."""

import json
import threading
from datetime import timedelta
from http.client import RemoteDisconnected

import pytest

from amlr import fetch, httpclient
from amlr.search import load_concepts

C = load_concepts()

REPORT = {"DOI": "10.1/A", "type": "journal-article",
          "title": ["Deep learning classification of autism from resting-state fMRI"]}
COMPONENT = {"DOI": "10.1/C", "type": "component",
             "title": ["Graph neural networks on resting-state fMRI (supplementary data)"]}
OFF_TOPIC = {"DOI": "10.1/D", "type": "journal-article", "title": ["Deep learning for EEG seizure detection"]}
BY_ABSTRACT = {"DOI": "10.1/E", "type": "posted-content", "title": ["A new method"],
               "abstract": "<jats:p>Graph neural networks on resting state functional connectivity predict age</jats:p>"}
RESPONSES = {"q1": [REPORT, OFF_TOPIC], "q2": [dict(REPORT, DOI="10.1/a"), COMPONENT],
             "q3": [BY_ABSTRACT], "q4": []}


class FastStop(threading.Event):
    """A stop event whose backoff waits return at once."""

    def wait(self, timeout=None):
        return self.is_set()


@pytest.fixture
def crossref(tmp_path, monkeypatch):
    calls, failing = [], set()

    def fake_get(url, gate, stop, attempts=6):
        sq = next(q for q in RESPONSES if f"query.bibliographic={q}&" in url)
        calls.append(sq)
        if sq in failing:
            raise RemoteDisconnected("Remote end closed connection without response")
        return {"items": RESPONSES[sq], "total-results": 150 if sq == "q1" else len(RESPONSES[sq])}

    def fake_strategy(source, query, n, sha, run_at):
        p = tmp_path / f"{source}-{run_at.date().isoformat()}.txt"
        p.write_text(f"record_count: {n}\nquery:\n{query}\n", encoding="utf-8")
        return p

    monkeypatch.setattr(fetch, "crossref_subqueries", lambda c: list(RESPONSES))
    monkeypatch.setattr(fetch, "_crossref_get", fake_get)
    monkeypatch.setattr(fetch, "write_strategy", fake_strategy)
    return tmp_path, calls, failing


def test_crossref_resumes_only_the_missing_subqueries(crossref):
    out, calls, failing = crossref
    failing.add("q3")
    with pytest.raises(RuntimeError, match="1 of 4 sub-queries not fetched yet"):
        fetch._fetch_crossref(out)
    assert sorted(calls) == ["q1", "q2", "q3", "q4"]
    header, saved = fetch._crossref_load(out / fetch.CROSSREF_CHECKPOINT)
    assert set(saved) == {"q1", "q2", "q4"} and header["sessions"] == 1

    failing.clear()
    calls.clear()
    result = fetch._fetch_crossref(out)
    assert calls == ["q3"]  # the three saved sub-queries are not fetched again
    rows = [json.loads(line) for line in open(result["records_file"], encoding="utf-8")]
    assert [r["doi"] for r in rows] == ["10.1/a", "10.1/e"]  # first DOI occurrence only, in sub-query order
    assert rows[1]["abstract"] == "Graph neural networks on resting state functional connectivity predict age"
    assert result["skipped_non_report"] == {"component": 1}
    strategy = open(result["strategy_file"], encoding="utf-8").read()
    assert "in 2 session(s)" in strategy and "1 of 4 subqueries had more than 100 hits" in strategy
    assert 'skipped_non_report_matching_title: {"component": 1}' in strategy
    assert not (out / fetch.CROSSREF_CHECKPOINT).exists()
    assert (out / f"crossref-{result['strategy_file'][-14:-4]}.subqueries.jsonl").exists()


def test_crossref_stops_after_a_run_of_failures(crossref, monkeypatch):
    out, calls, failing = crossref
    failing.update(RESPONSES)  # an outage: every request fails
    monkeypatch.setattr(fetch, "CROSSREF_MAX_STREAK", 2)
    with pytest.raises(RuntimeError, match="4 of 4 sub-queries not fetched yet.*RemoteDisconnected"):
        fetch._fetch_crossref(out)


def test_changed_query_or_old_checkpoint_starts_over(tmp_path, monkeypatch):
    path = tmp_path / fetch.CROSSREF_CHECKPOINT
    line = json.dumps({"subquery": "q1", "items": []}) + "\n"
    fetch._crossref_open(path, "key-a")
    with path.open("a", encoding="utf-8") as fh:
        fh.write(line + '{"subquery": "q2", "ite')  # the second line was cut off by a crash
    header, done = fetch._crossref_open(path, "key-a")
    assert done == {"q1"} and header["sessions"] == 2
    assert path.read_text(encoding="utf-8").endswith(line)  # the cut-off line is gone

    header, done = fetch._crossref_open(path, "key-b")  # the query changed
    assert done == set() and header["sessions"] == 1

    with path.open("a", encoding="utf-8") as fh:
        fh.write(line)
    later = fetch._now() + timedelta(days=fetch.CROSSREF_RESUME_DAYS + 1)
    monkeypatch.setattr(fetch, "_now", lambda: later)
    assert fetch._crossref_open(path, "key-b")[1] == set()  # too old to resume


class _Response:
    def __init__(self, body: bytes, ctype: str = "application/json"):
        self.body, self.headers = body, {"Content-Type": ctype}

    def read(self, *a):
        return self.body

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _flaky(body: bytes, failures: int):
    calls = []

    def urlopen(req, timeout=None):
        calls.append(req)
        if len(calls) <= failures:
            raise RemoteDisconnected("Remote end closed connection without response")
        return _Response(body)

    return urlopen, calls


def test_crossref_get_retries_a_dropped_connection(monkeypatch):
    urlopen, calls = _flaky(b'{"message": {"items": [], "total-results": 0}}', failures=2)
    monkeypatch.setattr(fetch.urllib.request, "urlopen", urlopen)
    msg = fetch._crossref_get("https://api.crossref.org/works?q=x", fetch._Gate(1000), FastStop())
    assert msg == {"items": [], "total-results": 0} and len(calls) == 3


def test_http_client_retries_a_dropped_connection(monkeypatch):
    urlopen, calls = _flaky(b'{"ok": 1}', failures=1)
    monkeypatch.setattr(httpclient.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(httpclient.time, "sleep", lambda s: None)
    client = httpclient.HttpClient("amlr", "x@example.org", httpclient.RateLimitConfig(requests_per_sec=1000))
    assert client.fetch_json("https://example.org/") == {"ok": 1} and len(calls) == 2


def test_openalex_new_pull_does_not_append_to_an_earlier_one(tmp_path, monkeypatch):
    stamp = fetch._now().date().isoformat()
    (tmp_path / f"openalex-{stamp}.raw.jsonl").write_text('{"old": 1}\n{"old": 2}\n', encoding="utf-8")
    (tmp_path / "openalex.state.json").write_text(json.dumps({"query": "x", "done": True}), encoding="utf-8")
    work = {"id": "https://openalex.org/W1", "display_name": "BrainLM", "publication_year": 2024}
    monkeypatch.setattr(fetch, "_openalex_get", lambda url: {"results": [work], "meta": {"next_cursor": None}})
    monkeypatch.setattr(fetch, "write_strategy", lambda *a: tmp_path / "s.txt")
    result = fetch.fetch_openalex(tmp_path)
    assert result["records"] == 1
    assert len((tmp_path / f"openalex-{stamp}.raw.jsonl").read_text(encoding="utf-8").splitlines()) == 1


def _openalex_answer(monkeypatch, answer):
    def urlopen(req, timeout=None):
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(fetch.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(fetch.time, "sleep", lambda s: None)


def test_openalex_pauses_only_when_the_daily_budget_is_nearly_used(monkeypatch):
    page = b'{"results": [], "meta": {}}'
    ok = _Response(page)
    ok.headers = {"x-ratelimit-remaining": "0.95", "x-ratelimit-credits-used": "0.001"}
    _openalex_answer(monkeypatch, ok)
    assert "_amlr_stop" not in fetch._openalex_get("https://api.openalex.org/works")
    low = _Response(page)
    low.headers = {"x-ratelimit-remaining": "0.002", "x-ratelimit-credits-used": "0.001"}
    _openalex_answer(monkeypatch, low)
    assert "budget nearly used up" in fetch._openalex_get("https://api.openalex.org/works")["_amlr_stop"]


def test_openalex_budget_and_key_errors_are_explained(monkeypatch):
    import io
    import urllib.error

    spent = urllib.error.HTTPError("u", 429, "Too Many Requests", {"x-ratelimit-reset": "3600"},
                                   io.BytesIO(b'{"reason": "daily_budget"}'))
    _openalex_answer(monkeypatch, spent)
    with pytest.raises(fetch.CreditsExhausted, match="resets in 3600 s"):
        fetch._openalex_get("https://api.openalex.org/works")
    _openalex_answer(monkeypatch, urllib.error.HTTPError("u", 401, "Unauthorized", {}, io.BytesIO(b"")))
    with pytest.raises(PermissionError, match="OPENALEX_API_KEY"):
        fetch._openalex_get("https://api.openalex.org/works")
