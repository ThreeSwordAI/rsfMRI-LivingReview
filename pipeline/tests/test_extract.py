import json

from amlr.extract import disputed, reconcile, run
from amlr.llm import PANEL
from amlr.storage import read_jsonl, write_jsonl

BASE = {
    "task_type": "diagnosis", "condition": ["asd"], "datasets": ["abide"], "n_subjects": 871, "n_sites": 17,
    "input_modalities": ["rsfmri_only"], "model_name": "BrainGNN", "architecture": ["gnn"],
    "input_representation": ["static_fc"], "parcellation": "AAL-116", "is_foundation_model": False,
    "pretraining": "none", "ssl_objective": ["none"], "pretraining_n_scans": None, "adaptation": "not_applicable",
    "validation_scheme": "k_fold_cv", "subject_level_split": "yes", "external_validation": False,
    "confound_control": ["site", "age"], "harmonisation": "none", "linear_baseline": "outperformed",
    "uncertainty_reported": True, "code_available": False, "weights_available": False, "data_available": None,
    "preprocessing_pipeline": ["cpac"], "primary_result": "accuracy 0.71 (10-fold CV)",
    "attribution_method": ["pooling_or_mask_scores"], "attribution_level": ["roi"], "biomarker_claim": True,
    "attribution_reliability_tests": ["literature_comparison_only"], "physio_recorded": "not_reported",
    "physio_correction": ["not_reported"], "motion_handling": ["regression_24_plus", "scrubbing_censoring"],
    "denoising_text": "24 motion parameters, scrubbing", "gsr": "no", "arousal_control": ["none_reported"],
    "tr_s": 2.0, "tr_text": "1.5-3.0 s", "frequency_band": "0.01-0.1 Hz", "structural_connectome_input": False,
    "tractography": "not_applicable", "tractography_filtering": "not_applicable",
    "rob": {k: {"rating": "low", "why": "ok"} for k in [
        "D1_leakage_validation", "D2_sample_size_balance", "D3_confounding", "D4_bold_validity",
        "D5_generalisation", "D6_attribution_reliability", "D7_transparency"]},
    "notes": None,
}


def test_comparison_rules():
    b = dict(BASE, n_subjects=900, confound_control=["age", "site"], model_name="BRAINGNN", tr_s=2.4)
    assert disputed(BASE, b) == []  # counts within 10 %, sizes within 25 %, sets order-free, free text not compared
    c = dict(BASE, validation_scheme="holdout", n_subjects=500)
    assert set(disputed(BASE, c)) == {"validation_scheme", "n_subjects"}


def test_reconcile_majority_and_unresolved():
    b = dict(BASE, validation_scheme="holdout", gsr="yes")
    arb = dict(BASE, validation_scheme="holdout", gsr="not_reported")
    final, unresolved = reconcile(BASE, b, arb)
    assert final["validation_scheme"] == "holdout"
    assert final["gsr"] is None and unresolved == ["gsr"]
    assert final["rob.D1_leakage_validation"] == "low"


def test_run_calls_arbiter_only_for_disputes(tmp_path):
    corpus = tmp_path / "corpus.jsonl"
    write_jsonl(corpus, [{"id": "a", "phase": "included", "title": "t", "fulltext_txt_path": "x"},
                         {"id": "b", "phase": "included", "title": "u", "fulltext_txt_path": "y"}])
    answers = {("R1", "t"): BASE, ("R3", "t"): BASE,
               ("R1", "u"): BASE, ("R3", "u"): dict(BASE, gsr="yes"), ("R2", "u"): dict(BASE, gsr="yes")}
    rv_of = {m: rv for rv, m in PANEL.items()}
    calls = []

    def transport(url, headers, body, timeout):
        p = json.loads(body)
        title = p["messages"][1]["content"].split("Title: ", 1)[1].split("\n", 1)[0]
        rv = rv_of[p["model"]]
        calls.append((rv, title))
        return {"model": p["model"], "choices": [{"message": {"content": json.dumps(answers[(rv, title)])}, "finish_reason": "stop"}]}

    out = run(corpus, lambda r: "full text " * 100, workers=1, transport=transport,
              ledger=tmp_path / "votes.jsonl", final_path=tmp_path / "final.jsonl")
    assert out["extracted"] == 2 and out["with_unresolved_fields"] == 0
    assert ("R2", "t") not in calls and ("R2", "u") in calls
    rows = {r["id"]: r for r in read_jsonl(corpus)}
    assert rows["b"]["extraction"]["gsr"] == "yes"


def test_multilabel_fields_use_labelwise_majority():
    a = dict(BASE, motion_handling=["regression_24_plus", "scrubbing_censoring", "ica_aroma"])
    b = dict(BASE, motion_handling=["regression_24_plus", "exclusion_threshold", "scrubbing_censoring"])
    c = dict(BASE, motion_handling=["regression_24_plus", "ica_aroma"])
    final, unresolved = reconcile(a, b, c)
    assert final["motion_handling"] == ["ica_aroma", "regression_24_plus", "scrubbing_censoring"]
    assert "motion_handling" not in unresolved


def test_rob_three_way_split_resolves_to_some_concerns():
    rob = lambda r: {k: {"rating": r, "why": ""} for k in BASE["rob"]}
    final, unresolved = reconcile(dict(BASE, rob=rob("low")), dict(BASE, rob=rob("high")), dict(BASE, rob=rob("some_concerns")))
    assert final["rob.D1_leakage_validation"] == "some_concerns" and not any(u.startswith("rob.") for u in unresolved)


def test_availability_null_and_false_agree():
    assert "code_available" not in disputed(dict(BASE, code_available=None), dict(BASE, code_available=False))
    assert "code_available" in disputed(dict(BASE, code_available=True), dict(BASE, code_available=None))


def test_true_false_fields_treat_null_as_false():
    assert "biomarker_claim" not in disputed(dict(BASE, biomarker_claim=None), dict(BASE, biomarker_claim=False))
    assert "is_foundation_model" in disputed(dict(BASE, is_foundation_model=True), dict(BASE, is_foundation_model=None))
