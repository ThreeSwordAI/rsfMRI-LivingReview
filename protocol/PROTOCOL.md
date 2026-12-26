# Protocol: Deep learning and foundation models for rs-fMRI-based prediction, a living systematic review

Status: **Frozen 2026-12-25 (pre-search) and 2026-12-26 (pre-screening, tag `protocol-v1`); registered
on OSF 2026-12-26, doi:10.17605/OSF.IO/KS46R (https://osf.io/ks46r), after the panel's title/abstract screening
(amendment A1).** Planned at freezing: two freezes (`amlr freeze`): (1) **pre-search**,
before the full search is run; (2) **pre-screening**, after calibration on the seed set (§6),
followed by the tag `protocol-v1` and the OSF Registries submission, all before the first
screening decision. Changes after the first freeze are new, dated entries in the amendment log;
earlier text is never edited in place.

Reporting standard: PRISMA 2020 (Page et al., BMJ 2021;372:n71), checklist mapping in
`prisma_checklist.md`; the search is reported following PRISMA-S (Rethlefsen et al., 2021).
Living-review conventions follow Elliott et al. (2017).

Design decisions fixed before freezing (2026-12-25): reviewers pinned to model-specific
identifiers (§6); only openly licensed full texts go to Blablador, subscriber texts stay on FAU
infrastructure (§6); blind labels are primary in the validation (§6); a second human rater on
50 records (§6); conflict delegation to an LLM judge only with an audit (§6); a supplement check
on 30 studies (§7); pre-specified risk-of-bias criteria (§9); competing interests (§14). The
search is self-assessed with PRESS 2015 (§5).

## 1. Rationale (PRISMA 3)

Deep-learning models, and recently foundation models pretrained on tens of thousands of scans
(e.g. BrainLM, Brain-JEPA, BrainMass, a graph-transformer foundation model for functional
connectivity), are used to predict diagnoses, symptoms, cognition, age and sex from
resting-state fMRI. Three questions remain open across this literature.

1. **Validity of the prediction.** Brain-wide association studies need thousands of
   participants to replicate (Marek et al., Nature 2022), and brain-phenotype models learn
   stereotypical profiles that fail for individuals who do not fit them (Greene et al., Nature
   2022). How often deep-learning studies use subject-level splits, external or leave-site-out
   validation and linear baselines has not been assessed systematically.
2. **Reliability of attributions.** Saliency maps, attention weights and graph explanations are
   reported as "biomarkers"; a systematic review of graph neural networks found that only 6 of
   65 studies evaluated biomarker robustness with objective metrics (Chan et al., NeuroImage
   2025).
3. **What the BOLD signal carries.** Much of the slow resting-state signal reflects physiology
   and arousal: the global signal follows EEG vigilance (Wong et al., NeuroImage 2013), BOLD
   follows the slow envelope of band-limited neural power (Schölvinck et al., PNAS 2010;
   Mantini et al., PNAS 2007), breathing patterns change functional connectivity, differently
   in men and women (Lynch et al., Nat Commun 2020), and whole-brain tractography produces more
   invalid than valid bundles (Maier-Hein et al., Nat Commun 2017). How many prediction studies
   record or correct physiology, handle motion, use global signal regression or control
   arousal is unknown.

Existing reviews cover graph neural networks only (Tang et al., Neural Networks 2026; Chan et
al., 2025) or are disease-specific. A retrospectively registered review of graph neural networks
on brain connectomes, 2022–2026 (Udayakumar & Indhumathi, OSF doi:10.17605/OSF.IO/G694D) codes
abstracts only. No systematic review covers all deep-learning architectures and foundation
models for rs-fMRI prediction with full-text extraction of validation design, attribution
reliability and BOLD measurement validity, and none is kept up to date.

## 2. Objectives (PRISMA 4)

- **O1 Evidence map:** which deep-learning architectures and foundation models are used for
  rs-fMRI-based prediction, for which targets, populations and datasets?
- **O2 Validation and reproducibility:** data leakage, sample size, external or leave-site-out
  validation, comparison with linear baselines, and availability of code, weights and data.
- **O3 Attributions:** how are salient features and "biomarkers" produced, and was their
  reliability tested (randomisation sanity checks, stability across seeds, folds or sites,
  agreement between methods, test–retest, faithfulness)?
- **O4 BOLD measurement validity:** how many studies record and correct physiology, handle
  motion, use global signal regression and control arousal; which TR and frequency band they
  analyse; whether the dataset offers physiological recordings; and whether
  tractography-derived structural inputs are used and filtered.
- **O5 Foundation models:** pretraining data (scale, composition, rest versus task),
  objectives, adaptation, and whether gains hold against strong baselines and across sites.
- **O6 Clinical value and modality use:** is rs-fMRI used alone or with other inputs, and is
  there evidence beyond held-out accuracy (external validation, comparison with clinical
  predictors, calibration)? These questions are worded neutrally; both directions are reported.

## 3. Eligibility criteria (PRISMA 5)

See `PICO.md` (inclusion I1–I5, exclusion codes E1–E5 in order of precedence, edge rules).
Review type: systematic review under PRISMA 2020; dates: database inception to the run date;
language: English.

## 4. Information sources (PRISMA 6)

| Source | Interface | Role |
|---|---|---|
| OpenAlex | REST `api.openalex.org/works`, `title_and_abstract.search` | primary |
| Crossref | REST `api.crossref.org/works`, `query.bibliographic` | primary; no Boolean search, so one relevance query (top 100) per AND-combination and phrase, then the same Boolean logic applied locally to title + abstract; non-report types (e.g. `component`, `dataset`, `peer-review`) are removed before screening and counted in the strategy file |
| PubMed | NCBI E-utilities | primary |
| arXiv | `export.arxiv.org/api/query` | primary (all categories; title and abstract); queried as four sub-queries with the same logic (`amlr.search.render_arxiv`), because the API rejects the full query (HTTP 400); results merged by arXiv ID |
| bioRxiv and medRxiv | Europe PMC preprint index, `PUBLISHER:"bioRxiv"` or `PUBLISHER:"medRxiv"` | primary (the servers' own APIs have no keyword search) |
| IEEE Xplore | Command Search (web, FAU institutional access), Abstract field | primary; four queries within IEEE's 25-terms-per-clause and 10-wildcard limits (`amlr.search.render_ieee`), results exported as CSV |
| HAL | `api.archives-ouvertes.fr/search` | primary |
| SemOpenAlex | SPARQL `semopenalex.org/sparql` | fallback for metadata and citation lookups only, not a search source |
| Citation chasing | OpenAlex references and citing works of included studies | supplementary |
| Related reviews | Reference lists of Chan et al. 2025 and Tang et al. 2026 (and the included set of OSF g694d once published) | supplementary, also used as a recall check (§5) |

Not searched: Scopus and Web of Science (no programmatic access in the pipeline; their journal
coverage overlaps OpenAlex, Crossref and PubMed; reported as a limitation), NASA ADS
(astrophysics), Google Scholar (not reproducible).

Date coverage: database inception to the run date. Language: English.

## 5. Search strategy (PRISMA 7)

Concept blocks live in `search_strategies/concepts.yml`. The logic is
`(RS-FMRI OR (FMRI AND CONNECTIVITY) OR RS-DATASETS) AND (DEEP-LEARNING OR FOUNDATION-MODEL)
OR COMPOSITE-PHRASES`. The fMRI-and-connectivity branch catches functional-connectivity
studies whose title and abstract do not say "resting"; the dataset branch catches abstracts
that name a resting-state dataset (ABIDE, ADHD-200, REST-meta-MDD) instead of the modality; the
composite phrases name key models (BrainLM, Brain-JEPA, BrainMass, BrainGNN, BrainGB, Brain
Network Transformer, BrainNetCNN).
`amlr fetch` renders the per-source syntax and writes one dated file per source and run
(`search_strategies/<source>-<YYYY-MM-DD>.txt`) with the exact query string, run timestamp,
record count and SHA-256 of the raw payload. Sources without server-side Boolean search
(Crossref) are queried per combination and filtered locally with the same blocks; the filter
code version is recorded.

Sensitivity checks:

1. Before freezing, known-item recall on `search_strategies/seed_set.yml` (`amlr
   search-validate`, checking OpenAlex, arXiv and PubMed): every seed paper must be retrieved
   by at least one primary source.
2. After the first full search, recall against the studies included by Chan et al. (2025) and
   Tang et al. (2026) that meet `PICO.md`; the fraction retrieved is reported, and systematic
   misses lead to an amendment of the search.

Hit counts per source (`amlr search-count`) are recorded at freezing.

Search development (pilot 1, 2026-12-25, before deduplication): OpenAlex 6,628, PubMed 2,890,
arXiv 661 (sum of the sub-queries), bioRxiv and medRxiv 289, HAL 60; seed recall 13/15. The
misses were traced to abstracts that name only the dataset (Parisot et al. 2018; Heinsfeld et
al. 2018, found by PubMed only) or say "functional neuroimaging" instead of fMRI (Kim et al.
2021); the dataset block and two fMRI terms were added. Pilot 2 (2026-12-25, after these changes):
OpenAlex 7,716, PubMed 3,076, arXiv 798 (sum of four sub-queries), bioRxiv and medRxiv 305, HAL
71; seed recall 15/15 (OpenAlex alone 15/15).

Peer review of the search: the author completes the PRESS 2015 checklist as a self-assessment
before freezing (`search_strategies/press_self_assessment.md`). The search is not independently
peer reviewed before freezing; this is reported (PRISMA-S item 12). If a co-author reviews it
later, resulting changes are amendments.

## 6. Selection process (PRISMA 8)

- Deduplication: DOI canonicalisation, then normalised-title Jaccard ≥ 0.9 (`amlr.dedup`);
  merged records keep all source IDs.
- Reviewers: a panel of three large language models from different model families, served by
  Blablador at the Jülich Supercomputing Centre (`https://api.blablador.fz-juelich.de/v1`,
  OpenAI-compatible):

  | Role | Blablador model ID (2026-12-25) | Model | Family |
  |---|---|---|---|
  | R1 | `GPT-OSS-120b - an open model released by OpenAI in August 2025` | GPT-OSS-120b | OpenAI (open weights) |
  | R2 | `alias-qwen3.8-flash-next` | Qwen 3.8 Flash Next 125B | Alibaba Qwen |
  | R3 | `deepseek-v4.1-flash-at-hzdr` | DeepSeek V4.1 Flash | DeepSeek |
  | Judge (conflicts only, see below) | `alias-kimi-k31-pro` | Kimi K3.1 Pro | Moonshot AI |

  Each role uses a model-specific identifier, not Blablador's general aliases (`alias-fast`,
  `alias-large`), which are re-pointed to newer models without notice. GPT-OSS-120b has no
  model-specific alias, so its full model ID is used. If an identifier disappears, the pipeline
  stops instead of switching models. The model list (`/v1/models`) is checked before every
  screening or extraction batch; a changed or retired model is an amendment followed by
  re-calibration on the seed set.
- Rate limits: requests are throttled per model on the client (`[rate_limits]` in the LLM
  configuration), below Blablador's per-key limits, and one pipeline command runs at a time.
- Independence: each model screens every record in a fresh context, without access to the
  other models' votes. Instructions are the frozen screening prompt
  (`protocol/screening_prompt.md`, SHA-256 pinned at freezing), temperature 0.
- Output per vote: include/exclude, one exclusion code (E1–E5, `PICO.md`), confidence, and a
  ≤ 40-word rationale. Every vote is stored with reviewer, endpoint-reported model string,
  prompt SHA-256, timestamp and the raw response (`data/screening/*-votes.jsonl`).
- Decision rule (both stages): a record is included when ≥ 2 of 3 reviewers vote include. The
  exclusion reason is the majority code, or the highest-precedence code if all codes differ.
  Title/abstract: records without an abstract proceed to full text unless all three reviewers
  exclude on the title.
- Vote sequencing: R1 and R2 vote on every record; R3 votes where its vote can change the
  outcome (R1 and R2 disagree, both exclude a record without an abstract, or, at full text
  only, both exclude with different codes), so every inclusion decision equals that of a full
  three-vote majority. At title/abstract, differing exclusion codes are resolved by
  precedence, because PRISMA 2020 reports title/abstract exclusions without reasons. R3 also
  votes on a fixed 10 % audit sample (deterministic by record-ID hash), on which Fleiss' κ is
  reported.
- Full-text retrieval, in order: publisher text-and-data-mining APIs and open-access copies
  (`amlr fulltext`); a visible Chrome session over FAU institutional access, paced at ≥ 15 s per
  request and ≤ 40 records per host per run (`amlr fulltext-browser`); a click-through list for
  the author's browser (`amlr fulltext-list` / `fulltext-import`). Nothing is searched or
  downloaded outside these tiers. Records still without a full text are assessed on the
  abstract, flagged `assessment_basis: abstract_only`, and reported separately in the PRISMA
  flow and in a sensitivity analysis.
- Licensed full texts: only full texts under a Creative Commons licence (or another licence that
  permits text and data mining by third parties) are sent to Blablador. Subscriber-only full
  texts stay on FAU infrastructure: they are screened and extracted through the NHR@FAU LLM
  gateway (FAU's own computing centre, covered by FAU's licences), each reviewer role using the
  closest model available there, named in the amendment log before its first vote; endpoint and
  model are stored with every vote, and agreement is reported per endpoint. Without gateway access, such records are assessed on the abstract
  (`assessment_basis: abstract_only`) and enter the abstract-only sensitivity analysis.
- Full text: the same panel and rule, on text extracted from the retrieved report (at most
  60,000 characters; supplements are not retrieved).
- Agreement: Fleiss' κ across the panel and pairwise Cohen's κ, reported per stage.
- Calibration (after the full search, before screening): the seed records are taken from the
  deduplicated corpus and screened by the panel at title/abstract; every seed paper must be
  included. Otherwise the screening prompt is revised (amendment-log entry) and the check
  repeated. The pre-screening freeze and the OSF registration follow.
- Validation (after panel screening, by the author): the author labels a random sample of 200
  title/abstract records blind to the panel votes (sample fixed in
  `data/human_check/ta_sample.txt`) on the site's `/check/` page, plus all 1-of-3 split votes
  at full text. Panel sensitivity and specificity, with Wilson 95 % confidence intervals, are
  computed from the **blind** labels (primary analysis); because few of 200 random records are
  eligible, sensitivity on the seed set is reported as well; labels revised after seeing the votes are archived and reported as a secondary
  analysis.
  If title/abstract sensitivity is < 0.95, the prompt is amended and all records are
  re-screened. Labels are kept in the append-only ledger `data/human_check/labels.jsonl`. An
  author decision on a full-text split or a seed paper replaces the panel decision.
  A second human rater (a co-author or a trained colleague) labels a random 50 of the 200
  records, blind to the panel and to the author, for a human–human Cohen's κ that benchmarks
  panel–human agreement.
- Conflict resolution: for every full-text split and every extraction field with three
  different values, each model restates its answer with up to four verbatim quotes from the
  full text (`protocol/evidence_prompt.md`); quotes are checked against the text automatically,
  and the author decides from the evidence on `/check/`. If more than 150 conflicts are open at
  the end of a stage, they may be delegated to the judge (a fourth model family, table above),
  which decides only from the quoted evidence. The author audits a random 20 % (at least 30) of
  the judge's decisions; if author and judge agree on fewer than 90 % of them, the author
  resolves all delegated conflicts. Judge decisions are stored as `judge:<model>` and reported
  separately.
- Reproducibility caveat: served models are not bit-for-bit deterministic even at temperature
  0; the stored votes are the record of decision and are not regenerated. A model retired from
  the endpoint is replaced only by amendment, after re-calibration on the seed set.

## 7. Data collection process (PRISMA 9)

Extraction form: `protocol/extraction_prompt.md` (controlled vocabularies, JSON output),
piloted on 10 included studies and then frozen with `amlr freeze` before the remaining
extractions. R1 and R3 extract independently from the full text; coded fields are compared
exactly, list fields as sets (label-wise majority), counts within 10 %, sizes within 25 %;
only disputed fields are extracted by R2 and settled by majority; single-valued fields with
three different values go to evidence-based resolution (§6). Free-text fields are kept from
both extractors.

Every BOLD item separates "no" from "not reported", because the headline proportions depend on
it. Text beyond 60,000 characters and supplementary material are not read; items are therefore
coded "not reported in the main text". The author checks the supplements of a random sample of
30 included studies (fixed seed) for the BOLD items (group E) and the preprocessing pipeline and
reports the proportion of items absent from the main text but present in a supplement (95 % CI). Whether a dataset offers
physiological recordings (item V6 below) is coded once per dataset in `protocol/datasets.yml`,
created before the first extraction.
Missing items are recorded as missing, not imputed. Authors are not contacted for the initial
version.

## 8. Data items (PRISMA 10)

Full controlled vocabularies are defined in `protocol/extraction_prompt.md`.

- **A. Study and data:** prediction task; condition; datasets; number of participants and
  sites; other input modalities.
- **B. Model and foundation model:** architecture; input representation; foundation model
  (yes/no); pretraining type and objective; number of pretraining scans; adaptation strategy;
  parcellation.
- **C. Validation and reproducibility:** validation scheme; subject-level split; external
  validation; confounds controlled; harmonisation; comparison with a linear baseline;
  uncertainty reported; code, weights and data availability; preprocessing pipeline; primary
  result.
- **D. Attributions:** attribution method; level (ROI, edge, network, time point, voxel); a
  biomarker claim (yes/no); reliability tests performed.
- **E. BOLD measurement validity** (items V1–V7, so as not to clash with the exclusion codes):
  V1 physiology recorded and how it was corrected (recorded signals or data-driven methods such
  as ICA-FIX, aCompCor, white-matter/CSF regression); V2 motion handling and denoising; V3 global
  signal regression; V4 arousal or vigilance control; V5 TR and frequency band; V6 dataset offers
  physiological recordings; V7 tractography-derived structural connectome used as input,
  tractography type and filtering.

## 9. Risk of bias (PRISMA 11)

Domains D1–D3, D5 and D7 follow PROBAST+AI (Moons et al., BMJ 2025); D4 and D6 are specific to
this review. Each domain is rated low / some concerns / high with a reason of at most 20 words:
D1 data leakage and validation design; D2 sample size and class balance; D3 confounding (site,
age, sex, motion); D4 BOLD measurement validity; D5 generalisation (external or leave-site-out
evaluation); D6 attribution reliability (only for studies that claim biomarkers; otherwise not
applicable); D7 transparency (code, weights, data, preprocessing). R1 and R3 rate
independently and R2 settles disagreements; the rating is the majority, or "some concerns" if
all three differ. Pre-specified criteria:

| Domain | Low | Some concerns | High |
|---|---|---|---|
| D1 Leakage and validation | Subject-level split; feature selection, tuning and preprocessing fitted inside the training data only (nested CV or untouched test set) | Subject-level split, but selection or tuning on all data, or unclear | No subject-level split (e.g. windows of one subject in train and test) or test data used for model selection |
| D2 Sample size and balance | ≥ 100 participants per class (classification) or ≥ 200 (regression) in the evaluation data, and balanced data or balanced metrics | 50–99 per class (100–199 for regression), or imbalance > 1.5:1 without balanced metrics | < 50 per class (< 100 for regression) |
| D3 Confounding | Site, age, sex and head motion handled (regressed, matched, or shown not to drive predictions) | Some of these handled | None handled, although data are multi-site or groups differ in motion |
| D4 BOLD measurement validity | Physiological noise corrected (recorded physiology, ICA-FIX or aCompCor) and motion handled with censoring or strict exclusion; arousal considered | Motion handled, and no or only partial physiological correction (e.g. white-matter/CSF mean regression) | Realignment only, or denoising not reported |
| D5 Generalisation | External dataset or leave-site-out evaluation | Multi-site pooled cross-validation with site handled | Single-site internal validation only |
| D6 Attribution reliability (biomarker claims only) | At least one quantitative reliability test (stability across seeds, folds or sites; randomisation sanity check; faithfulness test) | Only qualitative comparison with the literature | No test |
| D7 Transparency | Code and preprocessing available, and trained weights or data access | Code or preprocessing partly available | Neither available |

## 10. Effect measures (PRISMA 12)

No pooled effect is planned. Reported performance is extracted as given (accuracy, balanced
accuracy, AUC, sensitivity and specificity, correlation, mean absolute error) with the
evaluation set it refers to. Study-level characteristics (e.g. use of global signal
regression, attribution reliability tests) are summarised as proportions with 95 % Wilson
confidence intervals.

## 11. Synthesis methods (PRISMA 13)

- Evidence maps: architecture × task, foundation model × downstream task, dataset × condition,
  and trends by year.
- Proportions with 95 % CIs for each BOLD item and each attribution reliability test, overall,
  by year and by dataset.
- Validation rigour against reported performance: accuracy against sample size, internal
  against external performance, with and without a linear baseline.
- Foundation models: pretraining scale against the gain over baselines.
- No meta-analysis or vote counting. Sensitivity analyses: syntheses repeated without
  abstract-only studies and without studies rated high risk in D1.

## 12. Reporting bias and certainty (PRISMA 14–15)

Small-study effects are examined by plotting reported accuracy against evaluation-set size;
preprint-only and peer-reviewed findings are compared. Certainty of each synthesis statement is
rated high / moderate / low from the number of independent studies and datasets supporting it,
their consistency, and the D1, D4 and D5 ratings.

## 13. Living-review procedures

- Searches are re-run monthly by a scheduled GitHub Action (`.github/workflows/living-update.yml`,
  on the 11th; `amlr update`) over a date window from the previous search date; new records are
  screened and extracted with the frozen prompts, and each update is a pull request reviewed by
  the author before merging. IEEE Xplore is searched locally at each update.
- Full texts for new records are retrieved locally after merging, with the tiers of §6.
- Each update produces a dated snapshot (`data/snapshots/<date>/`), an updated PRISMA flow and
  a change-log entry on the website.
- The manuscript is re-versioned when the synthesis changes materially (a new architecture or
  foundation-model class, a change of a headline proportion by more than 10 percentage points,
  or a change in a certainty rating).

## 14. Registration, support, competing interests, data availability (PRISMA 24–27)

- Registration: OSF Registries (Generalized Systematic Review Registration), submitted
  prospectively, before the first screening decision; the DOI is added here and on the Methods
  page. Registered 2026-12-26: doi:10.17605/OSF.IO/KS46R (https://osf.io/ks46r), after the panel's
  title/abstract screening (amendment A1).
- Support and funding: none specific; language models are served by Blablador at the Jülich
  Supercomputing Centre and, for subscriber full texts, by the NHR@FAU LLM gateway.
- Competing interests: declared by each author on the OSF registration form and in the paper.
  S. Bayer is affiliated with Siemens Healthineers, a manufacturer of MRI systems.
  Studies co-authored by a review author are flagged; their eligibility, extraction conflicts and
  risk of bias are not decided by that author alone but checked by another review author.
- Availability: code (`pipeline/`), search strings, decisions, extraction data and snapshots
  are public in this repository; subscriber full texts are never committed or redistributed.
- Use of AI tools: screening, extraction and evidence quotes are produced by the LLM panel
  described in §6 under human validation; any AI assistance with manuscript prose is archived in
  `paper/drafts/` and disclosed in the paper.

## Amendment log

| Date | Change | Reason |
|---|---|---|
| 2026-12-26 | **A1.** The OSF registration (doi:10.17605/OSF.IO/KS46R) was submitted after the panel's title/abstract screening of all 8,148 records, not before the first screening decision as planned (status line, §14). Methods are unchanged: protocol, prompts, panel models and search were frozen and tagged `protocol-v1` (commit `9008db6`, 10:17:08 UTC) before the first screening vote (10:17:41 UTC), and the registration states this. | The registration had not been submitted when the screening run was started (no OSF account yet). It was submitted the same day, before the author's validation, full-text retrieval and extraction. |
| 2026-12-26 | **A2.** NHR@FAU models for subscriber-only full texts (§6, "closest model available there"): R1 `gpt-oss-120b`, R2 `Qwen/Qwen3.6-35B-A3B-FP8`, R3 `deepseek-ai/DeepSeek-V4-Flash-0731`; judge (conflicts only) `RedHatAI/gemma-4-31B-it-FP8-block`. Named before their first vote. | Gateway access granted on 2026-12-26; models taken from the gateway's model list that day: the same model (R1) or the same family (R2 Qwen, R3 DeepSeek) as the Blablador panel. Kimi is not offered there, so the judge is a fourth family (Google Gemma). |
