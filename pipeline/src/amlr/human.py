"""Author validation and adjudication (PROTOCOL §6 "Validation", §7 unresolved fields).

`build_queue` writes the click-through queue served at /check/ on the site. The page keeps the
author's labels in the browser and exports them as JSON; `import_labels` appends that export to
the ledger `data/human_check/labels.jsonl` and `apply` writes the latest label per item into the
corpus. Rules for applying them:

- Title/abstract sample: an author include sends a panel-excluded record to full-text retrieval.
  An author exclude of a record the panel passed is reported, not applied, because the full-text
  assessment supersedes the title/abstract decision.
- Full-text splits and seed papers: the author decision replaces the panel decision.
- Extraction: the chosen value replaces an unresolved field and survives re-extraction.
"""

from __future__ import annotations

import hashlib
import math
import json
import re
from collections import Counter
from datetime import date, datetime, timezone
from pathlib import Path

import yaml

from .config import REPO_ROOT
from .extract import CODED, COUNTS, LEDGER as EXTRACTION_LEDGER, SIZES, field_values, load_prompt
from .schema import Decision, PrismaPhase, Stage
from .storage import locked, read_jsonl, rewrite_jsonl, write_jsonl

DIR = REPO_ROOT / "data" / "human_check"
LABELS = DIR / "labels.jsonl"
TA_SAMPLE = DIR / "ta_sample.txt"
QUEUE = REPO_ROOT / "assets" / "human_check.json"
SEEDS = REPO_ROOT / "protocol" / "search_strategies" / "seed_set.yml"
FORMAT = "amlr-human-check/1"
TA_SAMPLE_SIZE = 200
TA_SALT = "amlr-ta-validation-v1:"
# PROTOCOL §6: a second human rater labels a random 50 of the 200, blind to the panel and to the
# author. The 50 are fixed in ta_second_sample.txt; their labels go to their own ledger and never
# change a decision.
TA_SECOND = DIR / "ta_second_sample.txt"
TA_SECOND_SIZE = 50
TA_SECOND_SALT = "amlr-ta-second-rater-v1:"
SECOND_PREFIX = "second:"
REVIEWER = "author"
JUDGE = "judge:alias-kimi-k31-pro"  # LLM judge for audited conflict delegation (PROTOCOL §6)

VOCAB = {
    "task_type": ["diagnosis", "prognosis_or_conversion", "symptom_or_severity_score", "cognition_or_behaviour",
                  "brain_age", "sex", "treatment_response", "multiple", "other"],
    "condition": ["healthy_only", "ad_mci_dementia", "asd", "adhd", "schizophrenia_psychosis", "mdd", "bipolar",
                  "anxiety_ptsd", "parkinson", "epilepsy", "substance_use", "other"],
    "datasets": ["abide", "adni", "hcp", "ukb", "abcd", "adhd200", "rest_meta_mdd", "cobre", "srpbs", "fbirn",
                 "ppmi", "oasis", "private", "other"],
    "input_modalities": ["rsfmri_only", "smri", "dmri", "task_fmri", "eeg_meg", "genetics", "demographics_clinical",
                         "other"],
    "architecture": ["mlp", "cnn", "rnn", "gnn", "transformer", "graph_transformer", "autoencoder_vae", "gan",
                     "state_space", "hybrid", "other"],
    "input_representation": ["voxel_4d", "roi_timeseries", "static_fc", "dynamic_fc", "ica_components",
                             "regional_measures", "other"],
    "pretraining": ["none", "supervised_transfer", "self_supervised", "other"],
    "ssl_objective": ["masked_modelling", "contrastive", "latent_prediction", "reconstruction", "forecasting",
                      "other", "none"],
    "adaptation": ["full_finetuning", "partial_or_adapter", "frozen_or_linear_probe", "zero_shot", "not_applicable"],
    "validation_scheme": ["holdout", "k_fold_cv", "nested_cv", "leave_site_out", "external_test", "other",
                          "not_reported"],
    "subject_level_split": ["yes", "no", "unclear"],
    "confound_control": ["age", "sex", "site", "motion", "other", "none_reported"],
    "harmonisation": ["none", "combat_or_statistical", "domain_adaptation", "covariate_only", "not_reported"],
    "linear_baseline": ["outperformed", "comparable", "worse", "not_compared"],
    "preprocessing_pipeline": ["fmriprep", "cpac", "dpabi_dparsf", "conn", "hcp_minimal", "ukb_pipeline",
                               "custom_fsl_spm_afni", "other", "not_reported"],
    "attribution_method": ["none", "gradient_saliency", "integrated_gradients", "cam_gradcam", "lrp_deeplift",
                           "attention_weights", "perturbation_occlusion", "shap_lime", "gnn_explainer_subgraph",
                           "pooling_or_mask_scores", "model_weights", "other"],
    "attribution_level": ["roi", "edge", "network", "timepoint", "voxel", "individual", "not_applicable"],
    "attribution_reliability_tests": ["none", "randomisation_sanity_check", "stability_seeds_or_folds",
                                      "stability_sites_or_datasets", "test_retest", "agreement_between_methods",
                                      "faithfulness_deletion_insertion", "ground_truth_or_simulation",
                                      "literature_comparison_only"],
    "physio_recorded": ["yes", "no", "not_reported"],
    "physio_correction": ["retroicor", "rvt_hr_regression", "physio_toolbox", "ica_fix", "acompcor",
                          "wm_csf_regression", "other_model_based", "none", "not_reported"],
    "motion_handling": ["realignment_only", "regression_6_12", "regression_24_plus", "scrubbing_censoring",
                        "exclusion_threshold", "ica_aroma", "other", "not_reported"],
    "gsr": ["yes", "no", "both_compared", "not_reported"],
    "arousal_control": ["none_reported", "eyes_state_specified", "eye_tracking_video", "eeg_vigilance",
                        "sleep_questionnaire", "drowsy_runs_excluded", "global_signal_amplitude", "other"],
    "tractography": ["deterministic", "probabilistic", "not_reported", "not_applicable"],
    "tractography_filtering": ["sift_or_commit_or_similar", "none", "not_reported", "not_applicable"],
    **{f: [True, False] for f in ("is_foundation_model", "external_validation", "uncertainty_reported",
                                  "code_available", "weights_available", "data_available", "biomarker_claim",
                                  "structural_connectome_input")},
}
ROB_LEVELS = ["low", "some_concerns", "high", "not_applicable"]
_DEF_TEXT = {
    "task_type": "prediction task",
    "condition": "conditions studied (list)",
    "datasets": "datasets used (list)",
    "input_modalities": "model inputs besides rs-fMRI (list; rsfmri_only if none)",
    "architecture": "model architecture (list)",
    "input_representation": "how rs-fMRI enters the model (list)",
    "pretraining": "pretraining type",
    "ssl_objective": "self-supervised objective (list)",
    "adaptation": "how the pretrained model is adapted",
    "validation_scheme": "validation scheme behind the main result",
    "subject_level_split": "all data of one participant in the same split",
    "confound_control": "confounds controlled (list)",
    "harmonisation": "site harmonisation",
    "linear_baseline": "proposed model against a linear or kernel baseline",
    "preprocessing_pipeline": "preprocessing pipeline (list)",
    "attribution_method": "attribution or explanation methods (list)",
    "attribution_level": "level of the attributions (list)",
    "attribution_reliability_tests": "tests of attribution reliability (list)",
    "physio_recorded": "cardiac or respiratory recordings acquired with this fMRI",
    "physio_correction": "physiological noise correction (list)",
    "motion_handling": "head-motion handling (list)",
    "gsr": "global signal regression",
    "arousal_control": "arousal or vigilance control (list)",
    "tractography": "tractography type",
    "tractography_filtering": "tractography filtering",
    "is_foundation_model": "pretrained at scale and adapted to downstream tasks (true/false)",
    "external_validation": "evaluated on an independent dataset or unseen sites (true/false)",
    "uncertainty_reported": "main result has SD, CI or a significance test (true/false)",
    "code_available": "true only if a code repository or archive is named",
    "weights_available": "true only if trained weights are released in a named repository",
    "data_available": "true only if a data repository or archive is named",
    "biomarker_claim": "salient features presented as biomarkers (true/false)",
    "structural_connectome_input": "tractography-derived structural connectome is an input (true/false)",
}
FIELD_DEFS = {
    **{f: _DEF_TEXT[f] + (", one of " + ", ".join(map(str, v)) if not isinstance(v[0], bool) else "")
       for f, v in VOCAB.items()},
    "n_subjects": "number of participants in the main prediction experiment (integer)",
    "n_sites": "number of acquisition sites in the main experiment (integer)",
    "pretraining_n_scans": "number of scans used for pretraining (integer)",
    "tr_s": "repetition time in seconds of the main dataset",
    **{f"rob.{d}": f"risk of bias, domain {d}: low, some_concerns or high"
                   + (" (not_applicable without a biomarker claim)" if d.startswith("D6") else "")
       for d in ("D1_leakage_validation", "D2_sample_size_balance", "D3_confounding", "D4_bold_validity",
                 "D5_generalisation", "D6_attribution_reliability", "D7_transparency")},
}


def _norm_title(t: str | None) -> str:
    return re.sub(r"[^a-z0-9]+", "", (t or "").lower())


def _authors(r: dict) -> str:
    a = r.get("authors") or []
    return "; ".join(a[:3]) + (" et al." if len(a) > 3 else "")


def _link(r: dict) -> str | None:
    if r.get("doi"):
        return f"https://doi.org/{r['doi']}"
    if r.get("arxiv_id"):
        return f"https://arxiv.org/abs/{r['arxiv_id']}"
    return None


def _votes(r: dict, stage: str) -> dict | None:
    ds = [d for d in r.get("decisions") or [] if d.get("stage") == stage]
    panel = next((d for d in reversed(ds) if d.get("reviewer") == "panel"), None)
    if panel is None:
        return None
    return {
        "include": panel.get("include"), "reason": panel.get("reason"), "votes": panel.get("votes"),
        "reviewers": [{"r": d["reviewer"], "model": d.get("model"), "include": d.get("include"),
                       "reason": d.get("reason"), "confidence": d.get("confidence"),
                       "rationale": d.get("rationale")}
                      for d in ds if d.get("reviewer") not in ("panel", REVIEWER, JUDGE)],
    }


def _item(r: dict) -> dict:
    return {"id": r["id"], "title": r.get("title"), "authors": _authors(r), "year": r.get("year"),
            "venue": r.get("venue"), "link": _link(r), "abstract": r.get("abstract"),
            "phase": r.get("phase"), "abstract_only": r.get("assessment_basis") == "abstract_only"}


def ta_sample(records: list[dict]) -> list[str]:
    """The fixed random sample of title/abstract decisions (frozen in ta_sample.txt once drawn)."""

    if TA_SAMPLE.exists():
        return [x for x in TA_SAMPLE.read_text(encoding="utf-8").split() if x]
    pool = [r["id"] for r in records if _votes(r, Stage.title_abstract.value)]
    ids = sorted(pool, key=lambda i: hashlib.sha256((TA_SALT + i).encode()).hexdigest())[:TA_SAMPLE_SIZE]
    TA_SAMPLE.parent.mkdir(parents=True, exist_ok=True)
    TA_SAMPLE.write_text("\n".join(ids) + "\n", encoding="utf-8")
    return ids


def ta_second_sample(ta_ids: list[str]) -> list[str]:
    """The second rater's fixed random 50 of the title/abstract sample (frozen once drawn)."""

    if TA_SECOND.exists():
        return [x for x in TA_SECOND.read_text(encoding="utf-8").split() if x]
    ids = sorted(ta_ids, key=lambda i: hashlib.sha256((TA_SECOND_SALT + i).encode()).hexdigest())[:TA_SECOND_SIZE]
    TA_SECOND.parent.mkdir(parents=True, exist_ok=True)
    TA_SECOND.write_text("\n".join(ids) + "\n", encoding="utf-8")
    return ids


def _second_ledger(ledger: Path) -> Path:
    return ledger.with_name("labels_second.jsonl")


def _is_split(r: dict) -> bool:
    v = _votes(r, Stage.full_text.value)
    return bool(v) and v["votes"] in ("1/3", "2/3")


def _extraction_votes() -> dict[str, dict[str, dict]]:
    _, _, sha = load_prompt()
    out: dict[str, dict[str, dict]] = {}
    for v in read_jsonl(EXTRACTION_LEDGER):
        if v.get("prompt_sha256") == sha and v.get("data") is not None:
            out.setdefault(v["record_id"], {})[v["reviewer"]] = v["data"]
    return out


def _field_kind(f: str) -> str:
    if f.startswith("rob."):
        return "rob"
    if f in COUNTS:
        return "count"
    if f in SIZES:
        return "size"
    return "coded" if f in CODED else "other"


def _seed_ids(records: list[dict]) -> list[str]:
    seeds = yaml.safe_load(SEEDS.read_text(encoding="utf-8"))["seed"]
    by_doi = {(r.get("doi") or "").lower(): r["id"] for r in records if r.get("doi")}
    by_title = {_norm_title(r.get("title")): r["id"] for r in records if r.get("title")}
    out = []
    for s in seeds:
        rid = by_doi.get((s.get("doi") or "").lower()) or by_title.get(_norm_title(s["title"]))
        if rid and rid not in out:
            out.append(rid)
    return out


def build_queue(corpus: Path, out: Path = QUEUE) -> dict:
    records = read_jsonl(corpus)
    by_id = {r["id"]: r for r in records}
    for r in records:
        for alias in r.get("previous_ids") or []:
            by_id.setdefault(alias, r)

    ta = []
    ta_ids = ta_sample(records)
    second = set(ta_second_sample(ta_ids))
    for rid in ta_ids:
        r = by_id.get(rid)
        if r is not None:
            # No phase: after screening it is the panel's decision, and this queue is labelled blind.
            ta.append({**_item(r), "phase": None, "panel": _votes(r, Stage.title_abstract.value),
                       "second": rid in second or r["id"] in second})

    # Panel includes first: an error there changes the synthesis, an error in an exclude does not.
    splits = sorted((r for r in records if _is_split(r)),
                    key=lambda r: (not _votes(r, Stage.full_text.value)["include"], -(r.get("year") or 0)))
    from .evidence import latest as latest_evidence, recheck
    from .fulltext.dispatch import text_for

    ev = latest_evidence()
    texts: dict[str, str] = {}
    for k, row in ev.items():
        if k[1] not in texts:
            r = by_id.get(k[1])
            texts[k[1]] = (text_for(r) if r else None) or ""
        row["answer"] = recheck(row["answer"], texts[k[1]])
    ft = []
    for r in splits:
        panel = _votes(r, Stage.full_text.value)
        for v in panel["reviewers"]:
            a = ev.get(("ft_split", r["id"], v["r"]))
            if a:
                v["evidence"] = a["answer"]
        ft.append({**_item(r), "panel": panel, "panel_ta": _votes(r, Stage.title_abstract.value)})

    xvotes = _extraction_votes()
    ex = []
    for r in records:
        e = r.get("extraction") or {}
        if r.get("phase") != PrismaPhase.included.value or not e.get("unresolved"):
            continue
        votes = {k: field_values(v) for k, v in xvotes.get(r["id"], {}).items()}
        fields = []
        for f in e["unresolved"]:
            fields.append({"field": f, "kind": _field_kind(f),
                           "vocab": ROB_LEVELS if f.startswith("rob.") else VOCAB.get(f),
                           "options": [{"by": k, "value": votes[k].get(f),
                                        "evidence": ((ev.get(("extraction", r["id"], k)) or {}).get("answer") or {})
                                        .get("fields", {}).get(f)}
                                       for k in ("R1", "R3", "R2") if k in votes]})
        ex.append({**_item(r), "fields": fields,
                   "context": {k: e.get(k) for k in ("task_type", "condition", "datasets", "n_subjects",
                                                      "architecture", "model_name", "is_foundation_model",
                                                      "validation_scheme", "primary_result",
                                                      "notes", "notes_alt")}})

    seeds = []
    for rid in _seed_ids(records):
        r = by_id[rid]
        stage = Stage.full_text.value if _votes(r, Stage.full_text.value) else Stage.title_abstract.value
        seeds.append({**_item(r), "stage": stage, "panel": _votes(r, stage)})

    queue = {"format": FORMAT, "built_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
             "queues": {"ta_sample": ta, "ft_split": ft, "extraction": ex, "seeds": seeds}}
    body = json.dumps(queue["queues"], ensure_ascii=False, sort_keys=True).encode("utf-8")
    queue["queue_sha256"] = hashlib.sha256(body).hexdigest()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(queue, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return {k: len(v) for k, v in queue["queues"].items()}


def _key(row: dict) -> tuple:
    return (row["queue"], row["record_id"], row.get("field"))


def import_labels(path: Path, ledger: Path = LABELS) -> dict:
    """Append an export to the author's ledger, or a second rater's export to labels_second.jsonl."""

    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if data.get("format") != FORMAT:
        raise ValueError(f"{path} is not a {FORMAT} export")
    reviewer = data.get("reviewer") or REVIEWER
    second = reviewer.startswith(SECOND_PREFIX)
    target = _second_ledger(ledger) if second else ledger
    seen = {(*_key(r), r.get("at")) for r in read_jsonl(target)} if target.exists() else set()
    new = []
    for row in data.get("labels") or []:
        if row.get("queue") not in ("ta_sample", "ft_split", "extraction", "seeds") or not row.get("record_id"):
            continue
        if second and row.get("queue") != "ta_sample":
            continue
        if (*_key(row), row.get("at")) in seen:
            continue
        new.append({**row, "imported_from": Path(path).name, "queue_sha256": data.get("queue_sha256"),
                    "reviewer": reviewer})
    write_jsonl(target, new)
    return {"reviewer": reviewer, "ledger": target.name, "new_labels": len(new),
            "in_file": len(data.get("labels") or [])}


def latest_labels(ledger: Path = LABELS) -> dict[tuple, dict]:
    out: dict[tuple, dict] = {}
    for row in read_jsonl(ledger) if ledger.exists() else []:
        k = _key(row)
        # Append-only: the last row per item wins, except that a judge never overrides the author.
        if row.get("reviewer") == JUDGE and out.get(k, {}).get("reviewer", REVIEWER) != JUDGE and k in out:
            continue
        out[k] = row
    return out


def _decision(label: dict, stage: Stage) -> dict:
    note = (label.get("note") or "").strip()
    seen = " (panel votes seen before deciding)" if label.get("saw_panel") else " (blind)"
    who = label.get("reviewer") or REVIEWER
    return Decision(reviewer=who, stage=stage, include=bool(label["include"]),
                    reason=None if label["include"] else (label.get("reason") or who),
                    at=date.fromisoformat((label.get("at") or date.today().isoformat())[:10]),
                    rationale=(note + seen).strip()).model_dump(mode="json")


def _set_decision(r: dict, d: dict) -> None:
    r["decisions"] = [x for x in r.get("decisions") or []
                      if not (x.get("reviewer") in (REVIEWER, JUDGE) and x.get("stage") == d["stage"])] + [d]


def apply(corpus: Path, ledger: Path = LABELS) -> dict:
    labels = latest_labels(ledger)
    counts: Counter[str] = Counter()
    with locked(corpus):
        records = read_jsonl(corpus)
        by_id = {r["id"]: r for r in records}
        for r in records:
            for alias in r.get("previous_ids") or []:
                by_id.setdefault(alias, r)
        for (queue, rid, field), lab in labels.items():
            r = by_id.get(rid)
            if r is None:
                counts["unknown_record"] += 1
                continue
            if queue == "extraction":
                e = r.get("extraction")
                if not e or "value" not in lab:
                    continue
                resolved = e.setdefault("author_resolved", {})
                resolved[field] = {"value": lab["value"], "chosen_from": lab.get("chosen_from"), "at": lab.get("at"),
                                   "by": lab.get("reviewer") or REVIEWER}
                e[field] = lab["value"]
                e["unresolved"] = [f for f in e.get("unresolved") or [] if f != field]
                counts["extraction_fields"] += 1
                continue
            if lab.get("include") is None:  # "unsure": kept in the ledger, not applied
                counts["unsure"] += 1
                continue
            stage = Stage.title_abstract if queue == "ta_sample" else Stage.full_text
            if queue == "seeds" and not _votes(r, Stage.full_text.value):
                stage = Stage.title_abstract
            _set_decision(r, _decision(lab, stage))
            if stage is Stage.title_abstract:
                if lab["include"] and r.get("phase") == PrismaPhase.screened_out.value:
                    r["phase"] = PrismaPhase.screened_in.value
                    counts["sent_to_full_text"] += 1
                elif not lab["include"] and r.get("phase") != PrismaPhase.screened_out.value:
                    counts["ta_exclude_not_applied"] += 1
            else:
                new = PrismaPhase.included if lab["include"] else PrismaPhase.excluded_eligibility
                if r.get("phase") != new.value:
                    counts[f"overridden_to_{new.value}"] += 1
                r["phase"] = new.value
            counts[f"applied_{queue}"] += 1
        rewrite_jsonl(corpus, records)
    return dict(counts)


def wilson(k: int, n: int, z: float = 1.96) -> list[float] | None:
    """Wilson score 95 % interval for k successes in n (PROTOCOL §6)."""

    if not n:
        return None
    p, z2 = k / n, z * z
    centre, half = (p + z2 / (2 * n)) / (1 + z2 / n), z * math.sqrt(p * (1 - p) / n + z2 / (4 * n * n)) / (1 + z2 / n)
    return [round(max(0.0, centre - half), 4), round(min(1.0, centre + half), 4)]


def _kappa(pairs: list[tuple[bool, bool]]) -> dict:
    n = len(pairs)
    if not n:
        return {"pairs": 0, "agreement": None, "cohen_kappa": None}
    po = sum(a == b for a, b in pairs) / n
    pa, pb = sum(a for a, _ in pairs) / n, sum(b for _, b in pairs) / n
    pe = pa * pb + (1 - pa) * (1 - pb)
    return {"pairs": n, "agreement": round(po, 4), "agreement_ci95": wilson(sum(a == b for a, b in pairs), n),
            "cohen_kappa": round((po - pe) / (1 - pe), 4) if pe < 1 else None}


def second_rater_report(corpus: Path, ledger: Path = LABELS) -> dict:
    """PROTOCOL §6: human–human Cohen's κ on the second rater's random 50 (both raters' blind
    answers, include vs exclude; "unsure" left out), next to panel–human κ on the same records."""

    second = _second_ledger(ledger)
    if not second.exists():
        return {"labelled": 0}
    by_id: dict[str, dict] = {}
    for r in read_jsonl(corpus):
        by_id[r["id"]] = r
        for alias in r.get("previous_ids") or []:
            by_id.setdefault(alias, r)
    author = {}
    for (q, rid, _), lab in latest_labels(ledger).items():
        b = lab.get("blind") or {}
        if q == "ta_sample" and rid in by_id and b.get("include") is not None:
            author[by_id[rid]["id"]] = bool(b["include"])
    raters: dict[str, dict[str, bool | None]] = {}
    for row in read_jsonl(second):  # append-only: the last row per record wins
        if row.get("queue") == "ta_sample" and row.get("record_id") in by_id:
            b = row.get("blind") or row
            raters.setdefault(row.get("reviewer") or "second", {})[by_id[row["record_id"]]["id"]] = b.get("include")
    out = {}
    for name, labels in raters.items():
        labels = {k: bool(v) for k, v in labels.items() if v is not None}
        panel = {k: bool(v["include"]) for k in labels if (v := _votes(by_id[k], Stage.title_abstract.value))}
        both = [k for k in labels if k in author]
        out[name.removeprefix(SECOND_PREFIX)] = {
            "labelled": len(labels),
            "author_vs_second_rater": _kappa([(author[k], labels[k]) for k in both]),
            "panel_vs_author_same_records": _kappa([(panel[k], author[k]) for k in both if k in panel]),
            "panel_vs_second_rater": _kappa([(panel[k], labels[k]) for k in labels if k in panel]),
        }
    return out


def validation_report(corpus: Path, ledger: Path = LABELS) -> dict:
    """PROTOCOL §6: sensitivity and specificity from the blind labels (primary), from the labels
    as finally decided (secondary), and on the seed set, since few of 200 random records are
    eligible."""

    from .calibration import find_seeds, load_seeds

    seeds = [r for _, r, _ in find_seeds(read_jsonl(corpus), load_seeds()) if r]
    voted = [v for v in (_votes(r, Stage.title_abstract.value) for r in seeds) if v]
    included = sum(1 for v in voted if v["include"])
    return {
        "primary_blind_labels": report(corpus, ledger, blind=True),
        "secondary_final_labels": report(corpus, ledger, blind=False),
        "seed_set_title_abstract": {"seeds_in_corpus": len(seeds), "panel_included": included,
                                    "sensitivity": included / len(voted) if voted else None,
                                    "sensitivity_ci95": wilson(included, len(voted))},
        "second_rater": second_rater_report(corpus, ledger),
    }


def report(corpus: Path, ledger: Path = LABELS, blind: bool = False) -> dict:
    """Panel sensitivity/specificity against the author on the title/abstract sample, and
    agreement on full-text splits (PROTOCOL §6)."""

    labels = latest_labels(ledger)
    by_id = {}
    for r in read_jsonl(corpus):
        by_id[r["id"]] = r
        for alias in r.get("previous_ids") or []:
            by_id.setdefault(alias, r)
    out: dict = {}
    for queue, stage in (("ta_sample", Stage.title_abstract), ("ft_split", Stage.full_text)):
        tp = fn = tn = fp = not_blind = 0
        for (q, rid, _), lab in labels.items():
            if q != queue or rid not in by_id:
                continue
            if queue == "ta_sample":
                if lab.get("saw_panel") and not lab.get("blind"):
                    not_blind += 1
                if blind:
                    # Primary analysis (PROTOCOL §6): the first answer, given before the panel's votes
                    # were shown. A label decided after peeking at the votes has none and is left out.
                    if not lab.get("blind"):
                        continue
                    lab = lab["blind"]
            if lab.get("include") is None:
                continue
            panel = _votes(by_id[rid], stage.value)
            if panel is None:
                continue
            if lab["include"]:
                tp, fn = tp + bool(panel["include"]), fn + (not panel["include"])
            else:
                tn, fp = tn + (not panel["include"]), fp + bool(panel["include"])
        n = tp + fn + tn + fp
        po = (tp + tn) / n if n else None
        pe = (((tp + fp) * (tp + fn) + (tn + fn) * (tn + fp)) / n**2) if n else None
        out[queue] = {"labelled": n, "author_include": tp + fn, "panel_tp": tp, "panel_fn": fn,
                      "panel_tn": tn, "panel_fp": fp,
                      "sensitivity": tp / (tp + fn) if tp + fn else None,
                      "sensitivity_ci95": wilson(tp, tp + fn),
                      "specificity": tn / (tn + fp) if tn + fp else None,
                      "specificity_ci95": wilson(tn, tn + fp),
                      "agreement": po,
                      "cohen_kappa": (po - pe) / (1 - pe) if n and pe is not None and pe < 1 else None,
                      "seen_panel_before_deciding": not_blind}
    out["extraction_fields_resolved"] = sum(1 for k in labels if k[0] == "extraction")
    out["seeds_labelled"] = sum(1 for k in labels if k[0] == "seeds")
    return out
