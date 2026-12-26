# OSF registration — prefill text (Generalized Systematic Review Registration)

Paste these answers into the OSF Registries form "Generalized Systematic Review Registration",
then add the DOI to `PROTOCOL.md` §14 and the Methods page. The protocol, prompts, panel models
and search strategy were frozen and tagged `protocol-v1` (GitHub commit `9008db6`, 26 December
2026, 10:17 UTC) before the first screening vote of the main run. The registration itself is
submitted after the title/abstract screening by the panel; the stage of the review at
registration is stated below.

**Title:** Deep learning and foundation models for rs-fMRI-based prediction: a living systematic
review (PRISMA 2020)

**Description:** Living systematic review of deep-learning models and foundation models that make
individual-level predictions (diagnosis, prognosis, symptoms, cognition, behaviour, brain age,
sex, treatment response) from resting-state functional MRI in humans. Besides an evidence map, the
review assesses validation design and data leakage, the reliability of feature attributions
("biomarkers"), and how studies handle the non-neural components of the BOLD signal (physiology,
head motion, global signal, arousal, TR and frequency band, tractography-derived inputs).
Screening and extraction use a panel of three large language models under human validation;
the protocol, search strings, decisions and data are public at
https://github.com/ThreeSwordAI/rsfMRI-LivingReview.

**Contributors:** Mahfuzur Rahman Chowdhury (Pattern Recognition Lab, FAU), Siming Bayer (Siemens
Healthineers), Andreas Maier (Pattern Recognition Lab, FAU), Sheethal Bhat (Pattern Recognition
Lab, FAU).

**Subjects:** Medicine and Health Sciences > Neuroscience; Engineering > Biomedical Engineering
and Bioengineering; Physical Sciences and Mathematics > Computer Sciences > Artificial
Intelligence and Robotics.

## Study information

- **Type of review:** Systematic review (living), PRISMA 2020; descriptive synthesis with evidence
  maps; no meta-analysis planned.
- **Review stages completed at registration:** preparation; search development and validation
  (seed recall 15/15 in pilot 2); the full search, run on 25–26 December 2026 (13,158 records,
  8,148 after deduplication; all 15 seed papers in the corpus); calibration of the screening panel
  on the 15 seed records (all 15 included with the frozen prompt); protocol freeze and tag
  `protocol-v1`; title/abstract screening of the 8,148 records by the LLM panel (26 December
  2026). Not started: the author's blind validation of the title/abstract decisions, full-text
  retrieval, full-text screening, extraction, synthesis.
- **Start date:** 2026-12-25 (protocol drafted). **End date:** open (living review, monthly
  updates).
- **Background:** Deep-learning and foundation models are increasingly used to predict clinical
  and behavioural phenotypes from rs-fMRI. Existing reviews cover graph neural networks only or
  single disorders; the validity of the predictions, the reliability of attributions and the
  control of non-neural BOLD components have not been assessed systematically across this
  literature.
- **Primary research questions:** O1 which architectures and foundation models are used, for
  which targets, populations and datasets; O2 how prediction is validated (leakage, sample size,
  external or leave-site-out validation, linear baselines, availability of code, weights, data);
  O3 how attributions are produced and whether their reliability is tested; O4 how studies handle
  physiology, motion, global signal regression, arousal, TR and frequency band, and
  tractography-derived inputs.
- **Secondary research questions:** O5 pretraining scale, objectives and adaptation of
  foundation models and whether gains hold against baselines and across sites; O6 whether rs-fMRI
  is used alone or with other inputs and whether evidence goes beyond held-out accuracy.
- **Expectations / hypotheses:** none pre-specified as hypotheses; questions are descriptive and
  evaluative, and both directions are reported.
- **Dependent variables:** validation design, attribution reliability tests, BOLD-validity items,
  reported performance.
- **Independent variables:** architecture, foundation model (yes/no), pretraining, task,
  condition, dataset, sample size, year.
- **Additional variables:** seven risk-of-bias domains (PROBAST+AI-based D1–D3, D5, D7; review-
  specific D4 BOLD measurement validity and D6 attribution reliability).
- **Software:** `amlr` pipeline (Python), repository above.
- **Funding:** none specific; language models served by Blablador (Jülich Supercomputing Centre)
  and, for subscriber-only full texts, the NHR@FAU LLM gateway.
- **Conflicts of interest:** S. Bayer is affiliated with Siemens Healthineers, a manufacturer of
  MRI systems; the other authors to declare on the form.
- **Overlapping authorships:** none known; studies co-authored by review authors are flagged and
  their eligibility and risk of bias are checked by a second author.

## Search strategy

- **Databases:** OpenAlex, Crossref, PubMed, arXiv, bioRxiv and medRxiv (via Europe PMC), IEEE
  Xplore, HAL. Supplementary: citation chasing of included studies (OpenAlex), reference lists of
  Chan et al. (2025) and Tang et al. (2026).
- **Interfaces:** REST APIs as listed in `PROTOCOL.md` §4; IEEE Command Search with CSV export.
- **Grey literature:** preprints (arXiv, bioRxiv, medRxiv), conference papers, HAL.
- **Inclusion criteria:** I1 human participants, resting-state fMRI as a model input; I2 a
  deep-learning or foundation model makes the prediction; I3 individual-level prediction evaluated
  on held-out data; I4 primary research (article, conference paper with results, preprint);
  I5 English, any date.
- **Exclusion criteria (precedence):** E1 not primary research; E2 not human resting-state fMRI;
  E3 no deep-learning or foundation model in the prediction; E4 no individual-level prediction
  evaluated on held-out data; E5 not in English.
- **Query strings:** `(rs-fMRI OR (fMRI AND connectivity) OR resting-state datasets) AND (deep
  learning OR foundation models) OR model-name phrases`; concept blocks in
  `protocol/search_strategies/concepts.yml`; exact strings per source and run in
  `protocol/search_strategies/<source>-<date>.txt`.
- **Search validation:** known-item recall on `protocol/search_strategies/seed_set.yml` (15/15 in
  pilot 2, and all 15 in the deduplicated corpus of the full search); PRESS 2015 self-assessment (`protocol/search_strategies/press_self_assessment.md`);
  recall against two prior reviews after the first full search.
- **Search dates:** all sources searched on 25–26 December 2026. Exact strings, run times, record
  counts and payload hashes are in the dated strategy files; counts per source and after
  deduplication in `data/corpus_manifest.json`.
- **Procedures to contact authors:** none in the first version.
- **Search expiration and repetition:** monthly re-runs (GitHub Action), dated snapshots.

## Screening

- **Stages:** title/abstract, then full text.
- **Screeners:** three LLMs from different families on Blablador (GPT-OSS-120b, Qwen 3.8 Flash
  Next, DeepSeek V4.1 Flash; pinned identifiers in `PROTOCOL.md` §6), temperature 0, frozen
  prompt; inclusion by majority (≥ 2 of 3); R3 votes where it can change the outcome and on a 10 %
  audit sample. Subscriber-only full texts are processed on the NHR@FAU gateway or assessed on the
  abstract.
- **Reliability:** Fleiss' and Cohen's κ; the author labels a random sample of 200
  title/abstract records blind (primary validation: sensitivity ≥ 0.95, otherwise the prompt is
  amended and all records are re-screened); a second human rater labels 50 of them.
- **Reconciliation:** full-text splits and extraction conflicts are argued with verbatim quotes
  checked against the text and decided by the author; if more than 150 conflicts remain, an LLM
  judge from a fourth model family may decide them, with an author audit of 20 % (≥ 90 %
  agreement required).

## Extraction

- **Entities:** task, condition, datasets, sample size and sites, other inputs; architecture,
  input representation, foundation-model pretraining and adaptation; validation scheme,
  subject-level split, external validation, confounds, harmonisation, linear baseline,
  availability of code, weights and data, preprocessing; attribution methods, level, biomarker
  claims, reliability tests; physiology recording and correction, motion handling, global signal
  regression, arousal control, TR, frequency band, tractography inputs and filtering.
- **Procedure:** two LLM extractors, the third as arbiter for disputed fields; label-wise majority
  for multi-label fields; three-way disagreements to the author. Form piloted on 10 studies, then
  frozen. Supplements of 30 random studies checked by hand for the BOLD items.

## Synthesis and quality assessment

- **Quality assessment:** seven-domain risk of bias with pre-specified criteria (`PROTOCOL.md`
  §9).
- **Synthesis plan:** evidence maps (architecture × task, foundation model × downstream task,
  dataset × condition, trends by year); proportions with 95 % CIs for BOLD items and attribution
  reliability tests; validation rigour against reported performance; foundation-model pretraining
  scale against gains. No meta-analysis. Sensitivity analyses without abstract-only studies and
  without studies at high risk in D1.
- **Living updates:** monthly searches, screening and extraction of new records with the frozen
  prompts; each update reviewed before merging; protocol changes are logged amendments.
