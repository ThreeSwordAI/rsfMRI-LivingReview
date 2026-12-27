import json

from amlr import human as h
from amlr.storage import read_jsonl, write_jsonl


def _panel(stage, include, votes, reason=None):
    return [{"reviewer": "R1", "stage": stage, "include": include, "reason": reason, "at": "2026-10-11"},
            {"reviewer": "panel", "stage": stage, "include": include, "reason": reason, "votes": votes}]


def _export(tmp_path, labels):
    f = tmp_path / "human-check-1.json"
    f.write_text(json.dumps({"format": h.FORMAT, "queue_sha256": "x", "labels": labels}))
    return f


def test_import_apply_and_report(tmp_path, monkeypatch):
    corpus, ledger = tmp_path / "corpus.jsonl", tmp_path / "labels.jsonl"
    write_jsonl(corpus, [
        {"id": "a", "phase": "screened_out", "decisions": _panel("title_abstract", False, "0/2", "E2")},
        {"id": "b", "phase": "included", "decisions": _panel("full_text", True, "2/3")},
        {"id": "c", "phase": "included", "extraction": {"unresolved": ["propulsion"], "propulsion": None}},
    ])
    f = _export(tmp_path, [
        {"queue": "ta_sample", "record_id": "a", "include": True, "saw_panel": False,
         "blind": {"include": True, "reason": None}, "at": "2026-10-14T10:00:00Z"},
        {"queue": "ft_split", "record_id": "b", "include": False, "reason": "E2", "note": "no hardware",
         "saw_panel": True, "at": "2026-10-14T10:01:00Z"},
        {"queue": "extraction", "record_id": "c", "field": "propulsion", "value": "wheels",
         "chosen_from": "R3", "at": "2026-10-14T10:02:00Z"},
    ])
    assert h.import_labels(f, ledger) == {"reviewer": "author", "ledger": "labels.jsonl", "new_labels": 3, "in_file": 3}
    assert h.import_labels(f, ledger)["new_labels"] == 0  # re-importing the same export adds nothing
    counts = h.apply(corpus, ledger)
    assert counts["sent_to_full_text"] == 1 and counts["overridden_to_excluded_eligibility"] == 1
    rows = {r["id"]: r for r in read_jsonl(corpus)}
    assert rows["a"]["phase"] == "screened_in"
    assert rows["b"]["phase"] == "excluded_eligibility"
    assert rows["b"]["decisions"][-1]["reviewer"] == "author" and rows["b"]["decisions"][-1]["reason"] == "E2"
    assert rows["c"]["extraction"]["propulsion"] == "wheels" and rows["c"]["extraction"]["unresolved"] == []
    rep = h.report(corpus, ledger)
    assert rep["ta_sample"]["panel_fn"] == 1 and rep["ta_sample"]["sensitivity"] == 0.0
    assert rep["ft_split"]["panel_fp"] == 1


def test_ta_exclude_does_not_undo_full_text_and_unsure_is_not_applied(tmp_path):
    corpus, ledger = tmp_path / "corpus.jsonl", tmp_path / "labels.jsonl"
    write_jsonl(corpus, [
        {"id": "a", "phase": "included", "decisions": _panel("title_abstract", True, "2/2")},
        {"id": "b", "phase": "included", "decisions": _panel("full_text", True, "2/3")},
    ])
    h.import_labels(_export(tmp_path, [
        {"queue": "ta_sample", "record_id": "a", "include": False, "reason": "E3", "at": "2026-10-14T10:00:00Z"},
        {"queue": "ft_split", "record_id": "b", "include": None, "at": "2026-10-14T10:00:00Z"},
    ]), ledger)
    counts = h.apply(corpus, ledger)
    assert counts["ta_exclude_not_applied"] == 1 and counts["unsure"] == 1
    assert {r["id"]: r["phase"] for r in read_jsonl(corpus)} == {"a": "included", "b": "included"}


def test_author_resolved_fields_survive_reextraction(tmp_path):
    from amlr.extract import _apply

    corpus = tmp_path / "corpus.jsonl"
    write_jsonl(corpus, [{"id": "c", "phase": "included", "extraction": {
        "propulsion": "wheels", "unresolved": [],
        "author_resolved": {"propulsion": {"value": "wheels", "chosen_from": "R3", "at": "t"}}}}])
    _apply(corpus, {"c": {"record_id": "c", "propulsion": None, "unresolved": ["propulsion"]}})
    e = read_jsonl(corpus)[0]["extraction"]
    assert e["propulsion"] == "wheels" and e["unresolved"] == [] and "author_resolved" in e


def test_quote_check_flags_fabricated_evidence():
    from amlr.evidence import _clean_evidence, _grams, _norm, verify

    text = "We built 12 robots.\nThe polar order para-\nmeter rises above 0.8 at high density."
    assert verify("the polar order parameter rises above 0.8", text) == "verbatim"
    assert verify("robots formed a perfect crystal at low density", text) == "not_found"
    ev = _clean_evidence([{"criterion": "I3", "quote": "We built 12 robots."}, {"quote": 3}], text,
                         _grams(_norm(text).split()))
    assert ev == [{"criterion": "I3", "quote": "We built 12 robots.", "check": "verbatim"}]


def test_judge_never_overrides_author(tmp_path):
    corpus, ledger = tmp_path / "corpus.jsonl", tmp_path / "labels.jsonl"
    write_jsonl(corpus, [{"id": "b", "phase": "included", "decisions": _panel("full_text", True, "2/3")}])
    h.import_labels(_export(tmp_path, [{"queue": "ft_split", "record_id": "b", "include": True,
                                        "at": "2026-10-14T10:00:00Z"}]), ledger)
    judged = tmp_path / "judge.json"
    judged.write_text(json.dumps({"format": h.FORMAT, "reviewer": h.JUDGE, "labels": [
        {"queue": "ft_split", "record_id": "b", "include": False, "reason": "E2", "at": "2026-10-17T10:00:00Z"}]}))
    h.import_labels(judged, ledger)
    h.apply(corpus, ledger)
    r = read_jsonl(corpus)[0]
    assert r["phase"] == "included" and r["decisions"][-1]["reviewer"] == "author"


def test_blind_labels_are_the_primary_analysis(tmp_path):
    corpus, ledger = tmp_path / "corpus.jsonl", tmp_path / "labels.jsonl"
    write_jsonl(corpus, [
        {"id": i, "phase": "screened_in" if inc else "screened_out", "doi": f"10.9/{i}",
         "decisions": _panel("title_abstract", inc, "2/2" if inc else "0/2", None if inc else "E3")}
        for i, inc in (("a", True), ("b", False), ("c", True))
    ] + [{"id": "seed", "doi": "10.1016/j.media.2021.102233", "phase": "screened_in",
          "decisions": _panel("title_abstract", True, "2/2")}])
    f = _export(tmp_path, [
        # blind answer include, revised to exclude after seeing the panel
        {"queue": "ta_sample", "record_id": "a", "include": False, "reason": "E4", "saw_panel": True,
         "blind": {"include": True, "reason": None}, "at": "2026-12-27T10:00:00Z"},
        # blind and never revised
        {"queue": "ta_sample", "record_id": "b", "include": False, "reason": "E3", "saw_panel": False,
         "blind": {"include": False, "reason": "E3"}, "at": "2026-12-27T10:01:00Z"},
        # the author looked at the votes before deciding: no blind answer
        {"queue": "ta_sample", "record_id": "c", "include": True, "saw_panel": True, "blind": None,
         "at": "2026-12-27T10:02:00Z"},
    ])
    h.import_labels(f, ledger)
    rep = h.validation_report(corpus, ledger)
    blind, final = rep["primary_blind_labels"]["ta_sample"], rep["secondary_final_labels"]["ta_sample"]
    assert blind["labelled"] == 2 and blind["panel_tp"] == 1 and blind["panel_tn"] == 1  # c is left out
    assert blind["sensitivity"] == 1.0 and blind["sensitivity_ci95"][1] == 1.0
    assert final["labelled"] == 3 and final["panel_fp"] == 1 and final["seen_panel_before_deciding"] == 1
    assert rep["seed_set_title_abstract"]["seeds_in_corpus"] == 1
    assert rep["seed_set_title_abstract"]["sensitivity"] == 1.0


def test_blind_queue_does_not_show_the_panel_decision(tmp_path, monkeypatch):
    corpus = tmp_path / "corpus.jsonl"
    write_jsonl(corpus, [{"id": "a", "title": "T", "phase": "screened_out",
                          "decisions": _panel("title_abstract", False, "0/2", "E2")}])
    monkeypatch.setattr(h, "TA_SAMPLE", tmp_path / "ta_sample.txt")
    monkeypatch.setattr(h, "TA_SECOND", tmp_path / "ta_second_sample.txt")
    out = tmp_path / "human_check.json"
    h.build_queue(corpus, out)
    item = json.loads(out.read_text(encoding="utf-8"))["queues"]["ta_sample"][0]
    assert item["phase"] is None and item["panel"]["include"] is False  # votes are shown only after deciding


def test_second_rater_gets_a_fixed_random_50_of_the_sample(tmp_path, monkeypatch):
    monkeypatch.setattr(h, "TA_SECOND", tmp_path / "ta_second_sample.txt")
    ids = [f"r{i}" for i in range(200)]
    first = h.ta_second_sample(ids)
    assert len(set(first)) == 50 and set(first) <= set(ids)
    assert h.ta_second_sample(list(reversed(ids))) == first  # frozen once drawn


def test_queue_marks_the_second_raters_records(tmp_path, monkeypatch):
    corpus = tmp_path / "corpus.jsonl"
    write_jsonl(corpus, [{"id": f"r{i}", "title": "T", "phase": "screened_out",
                          "decisions": _panel("title_abstract", False, "0/2", "E2")} for i in range(60)])
    monkeypatch.setattr(h, "TA_SAMPLE", tmp_path / "ta_sample.txt")
    monkeypatch.setattr(h, "TA_SECOND", tmp_path / "ta_second_sample.txt")
    out = tmp_path / "human_check.json"
    h.build_queue(corpus, out)
    items = json.loads(out.read_text(encoding="utf-8"))["queues"]["ta_sample"]
    assert len(items) == 60 and sum(it["second"] for it in items) == 50


def test_second_rater_labels_stay_apart_and_give_a_kappa(tmp_path):
    corpus, ledger = tmp_path / "corpus.jsonl", tmp_path / "labels.jsonl"
    panel = [("a", True), ("b", True), ("c", False), ("d", False)]
    write_jsonl(corpus, [{"id": i, "phase": "screened_in" if inc else "screened_out",
                          "decisions": _panel("title_abstract", inc, "2/2" if inc else "0/2", None if inc else "E2")}
                         for i, inc in panel])

    def rows(answers, hour):
        return [{"queue": "ta_sample", "record_id": i, "include": v, "saw_panel": False,
                 "blind": {"include": v, "reason": None if v else "E2"}, "at": f"2026-12-28T{hour}:0{n}:00Z"}
                for n, (i, v) in enumerate(answers)]

    h.import_labels(_export(tmp_path, rows([("a", True), ("b", True), ("c", False), ("d", True)], 10)), ledger)
    f2 = tmp_path / "human-check-second-sb-1.json"
    f2.write_text(json.dumps({"format": h.FORMAT, "queue_sha256": "x", "reviewer": "second:sb",
                              "labels": rows([("a", True), ("b", False), ("c", False), ("d", True)], 11)}))
    res = h.import_labels(f2, ledger)
    assert res["ledger"] == "labels_second.jsonl" and res["new_labels"] == 4
    assert len(read_jsonl(ledger)) == 4  # the author's ledger is untouched
    rep = h.validation_report(corpus, ledger)["second_rater"]["sb"]
    # author vs second rater: 3 of 4 agree; include rates 3/4 and 2/4, so p_e = 0.5 and kappa = 0.5
    assert rep["author_vs_second_rater"]["pairs"] == 4 and rep["author_vs_second_rater"]["cohen_kappa"] == 0.5
    assert rep["panel_vs_second_rater"]["cohen_kappa"] == 0.0 and rep["labelled"] == 4
