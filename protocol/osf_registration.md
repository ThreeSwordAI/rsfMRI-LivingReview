# OSF registration — answers per field (Generalized Systematic Review Registration)

**Registered on 26 December 2026: doi:10.17605/OSF.IO/KS46R (https://osf.io/ks46r), public.**
This file holds the answers as submitted, field by field in the order of the OSF form; the
registration is recorded in `PROTOCOL.md` (status line, §14, amendments A1 and A2).

Timing: the protocol, prompts, panel models and search strategy were frozen and tagged
`protocol-v1` (GitHub commit `9008db6`, 26 December 2026, 10:17:08 UTC) before the first
screening vote of the main run (10:17:41 UTC). The registration itself is submitted after the
panel's title/abstract screening, not before the first screening decision as planned in
`PROTOCOL.md` §14; the deviation is logged in the amendment log.

## Metadata

**Title:** Deep learning and foundation models for rs-fMRI-based prediction: a living systematic
review (PRISMA 2020)

**Description:** Living systematic review of deep-learning models and foundation models that make
individual-level predictions (diagnosis, prognosis, symptoms, cognition, behaviour, brain age,
sex, treatment response) from resting-state functional MRI in humans. Besides an evidence map, the
review assesses validation design and data leakage, the reliability of feature attributions
("biomarkers"), and how studies handle the non-neural components of the BOLD signal (physiology,
head motion, global signal, arousal, TR and frequency band, tractography-derived inputs).
Expected outputs: an evidence map of architectures, foundation models, tasks and datasets; the
proportion of studies meeting each validation, attribution and BOLD-validity criterion, with 95 %
confidence intervals; risk-of-bias ratings; and dated snapshots with a PRISMA 2020 flow, updated
monthly. Screening and extraction use a panel of three large language models under human
validation; the protocol, search strings, decisions and data are public at
https://github.com/ThreeSwordAI/rsfMRI-LivingReview (frozen version: tag `protocol-v1`).

**Contributors (in this order):** Mahfuzur Rahman Chowdhury (Pattern Recognition Lab, FAU),
Siming Bayer (Siemens Healthineers), Andreas Maier (Pattern Recognition Lab, FAU), Sheethal Bhat
(Pattern Recognition Lab, FAU).

**License:** CC-By Attribution 4.0 International.

**Subjects:** Medicine and Health Sciences > Medical Sciences > Neurosciences; Engineering >
Biomedical Engineering and Bioengineering; Physical Sciences and Mathematics > Computer Sciences >
Artificial Intelligence and Robotics.

**Tags:** systematic review; living review; resting-state fMRI; deep learning; foundation models;
PRISMA 2020; large language models.

## Review methods

**Type of review:** Systematic review (living), PRISMA 2020; descriptive synthesis with evidence
maps; no meta-analysis planned.

**Review stages:** Completed at registration: preparation; search development and validation
(seed recall 15/15 in pilot 2); the full search, run on 25–26 December 2026 (13,158 records,
8,148 after deduplication; all 15 seed papers in the corpus); calibration of the screening panel
on the 15 seed records (all 15 included with the frozen prompt); protocol freeze and tag
`protocol-v1`; title/abstract screening of the 8,148 records by the LLM panel (26 December
2026). Not started: the author's blind validation of the title/abstract decisions, full-text
retrieval, full-text screening, extraction, synthesis. The protocol, prompts, panel models and
search strategy were frozen and tagged `protocol-v1` (GitHub commit `9008db6`, 26 December 2026,
10:17:08 UTC) before the first screening vote (10:17:41 UTC); this registration follows the
panel's title/abstract screening.

**Current review stage:** Validation of the title/abstract screening: the author labels 200
random records blind to the panel's votes. Full-text retrieval follows.

**Start date:** 2026-12-25 (protocol drafted).

**End date:** open (living review, monthly updates).

**Background:** Deep-learning and foundation models are increasingly used to predict clinical
and behavioural phenotypes from rs-fMRI. Existing reviews cover graph neural networks only or
single disorders; the validity of the predictions, the reliability of attributions and the
control of non-neural BOLD components have not been assessed systematically across this
literature.

**Primary research question(s):** O1 which architectures and foundation models are used, for
which targets, populations and datasets; O2 how prediction is validated (leakage, sample size,
external or leave-site-out validation, linear baselines, availability of code, weights, data);
O3 how attributions are produced and whether their reliability is tested; O4 how studies handle
physiology, motion, global signal regression, arousal, TR and frequency band, and
tractography-derived inputs.

**Secondary research question(s):** O5 pretraining scale, objectives and adaptation of
foundation models and whether gains hold against baselines and across sites; O6 whether rs-fMRI
is used alone or with other inputs and whether evidence goes beyond held-out accuracy.

**Expectations / hypotheses:** None pre-specified as hypotheses; questions are descriptive and
evaluative, and both directions are reported.

**Dependent variable(s) / outcome(s) / main variables:** Validation design, attribution
reliability tests, BOLD-validity items, reported performance.

**Independent variable(s) / intervention(s) / treatment(s):** Architecture, foundation model
(yes/no), pretraining, task, condition, dataset, sample size, year.

**Additional variable(s) / covariate(s):** Seven risk-of-bias domains (PROBAST+AI-based D1–D3,
D5, D7; review-specific D4 BOLD measurement validity and D6 attribution reliability).

**Software:** `amlr` pipeline (Python), in the repository above.

**Funding:** None specific; language models served by Blablador (Jülich Supercomputing Centre)
and, for subscriber-only full texts, the NHR@FAU LLM gateway.

**Conflicts of interest:** S. Bayer is affiliated with Siemens Healthineers, a manufacturer of
MRI systems. Any further competing interests are declared by each author in the paper.

**Overlapping authorships:** None known; studies co-authored by review authors are flagged, and
their eligibility, extraction conflicts and risk of bias are checked by another review author.

## Search

**Databases:** OpenAlex, Crossref, PubMed, arXiv, bioRxiv and medRxiv (via Europe PMC), IEEE
Xplore, HAL.

**Interfaces:** REST APIs as listed in `PROTOCOL.md` §4; IEEE Xplore Command Search with CSV
export.

**Grey literature:** Preprints (arXiv, bioRxiv, medRxiv), conference papers, HAL.

**Inclusion and exclusion criteria:** Inclusion: I1 human participants, resting-state fMRI as a
model input; I2 a deep-learning or foundation model makes the prediction; I3 individual-level
prediction evaluated on held-out data; I4 primary research (article, conference paper with
results, preprint); I5 English, any date. Exclusion, in order of precedence: E1 not primary
research; E2 not human resting-state fMRI; E3 no deep-learning or foundation model in the
prediction; E4 no individual-level prediction evaluated on held-out data; E5 not in English.

**Query strings:** `(rs-fMRI OR (fMRI AND connectivity) OR resting-state datasets) AND (deep
learning OR foundation models) OR model-name phrases`; concept blocks in
`protocol/search_strategies/concepts.yml`; the exact string per source and run is in
`protocol/search_strategies/SOURCE-DATE.txt` (for example `pubmed-2026-12-25.txt`).

**Search validation procedure:** Known-item recall on `protocol/search_strategies/seed_set.yml`
(15/15 in pilot 2, and all 15 in the deduplicated corpus of the full search); PRESS 2015
self-assessment (`protocol/search_strategies/press_self_assessment.md`), no independent peer
review; recall against the studies included by Chan et al. (2025) and Tang et al. (2026) after
the first full search.

**Other search strategies:** Citation chasing of included studies (OpenAlex references and citing
works); reference lists of Chan et al. (2025) and Tang et al. (2026).

**Procedures to contact authors:** None in the first version.

**Results of contacting authors:** Not applicable.

**Search expiration and repetition:** Monthly re-runs by a scheduled GitHub Action over the window
since the previous search; IEEE Xplore searched locally at each update; dated snapshots.

**Search strategy justification:** The fMRI-and-connectivity branch catches functional-connectivity
studies that never say "resting"; the dataset branch catches abstracts that name a resting-state
dataset (ABIDE, ADHD-200, REST-meta-MDD) instead of the modality; the model-name phrases catch key
models. Sources with Boolean search receive the full logic; Crossref, which has none, receives one
relevance query per term combination, filtered locally with the same logic. Pilot 1 found 13 of 15
seed papers; the two branches were added after it, and pilot 2 found 15 of 15.

**Miscellaneous search strategy details:** All sources searched on 25–26 December 2026. Exact
strings, run times, record counts and payload hashes are in the dated strategy files; counts per
source and after deduplication in `data/corpus_manifest.json`. Records identified: OpenAlex 7,716;
PubMed 3,075; IEEE Xplore 831 (four queries, merged by article number); Crossref 608 (top 100 per
query, filtered locally; 39 non-report items left out); arXiv 552 (four sub-queries, merged by
arXiv ID); bioRxiv and medRxiv 305; HAL 71.

## Screening

**Screening stages:** Title/abstract, then full text. Full texts are retrieved through publisher
APIs and open access, then a browser session over FAU institutional access; records still
without a full text are assessed on the abstract and flagged.

**Screened fields / blinding:** Title/abstract: title, year, venue, keywords and abstract. Full
text: the extracted text, at most 60,000 characters; supplements are not read. Each model screens
every record in a fresh context without the other models' votes. The author's validation labels
are given blind to the panel's votes; the second rater is blind to the panel and to the author.

**Used exclusion criteria:** E1–E5 as above, one code per excluded report: the majority code, or
the highest-precedence code if all differ.

**Screener instructions:** The frozen screening prompt `protocol/screening_prompt.md` (SHA-256
`6caba789…`, pinned at freezing), temperature 0. Each vote gives include/exclude, one exclusion
code, a confidence and a rationale of at most 40 words.

**Screening reliability:** Fleiss' κ on a fixed 10 % audit sample on which all three models vote,
and pairwise Cohen's κ. The author labels 200 random title/abstract records blind; panel
sensitivity and specificity with Wilson 95 % CIs come from these blind labels (primary analysis;
sensitivity must reach 0.95, otherwise the prompt is amended and all records are re-screened).
Sensitivity on the seed set is also reported. A second human rater labels 50 of the 200 records
for a human–human Cohen's κ.

**Screening reconciliation procedure:** A record is included when at least 2 of 3 models vote
include; the third model votes only where it can change the outcome, so every decision equals a
full three-vote majority. Records without an abstract go to full text unless all three models
exclude on the title. Full-text splits are decided by the author from verbatim quotes that are
checked against the text; if more than 150 conflicts remain, an LLM judge from a fourth model
family may decide them, with an author audit of 20 % (at least 90 % agreement required).

**Sampling and sample size:** All records are screened. Validation sample: 200 random records,
fixed in `data/human_check/ta_sample.txt`; second rater: 50 of them; audit sample: 10 % of records,
fixed by record-ID hash.

**Screening procedure justification:** A panel of three models from different families makes the
screening of about 8,000 records and the monthly updates feasible; majority voting limits the
errors of single models; calibration on the seed set and blind human validation check
sensitivity.

**Data management and sharing:** Every vote is stored with reviewer, model string, prompt
SHA-256, timestamp and raw response in `data/screening/*-votes.jsonl` in the public repository
and is never regenerated; author labels are kept in `data/human_check/labels.jsonl`.

**Miscellaneous screening details:** Subscriber-only full texts are screened through the NHR@FAU
LLM gateway with the closest available models, named in the amendment log before their first
vote; only full texts with a licence that permits text and data mining go to Blablador.

## Extraction

**Entities to extract:** Task, condition, datasets, sample size and sites, other inputs;
architecture, input representation, foundation-model pretraining and adaptation; validation
scheme, subject-level split, external validation, confounds, harmonisation, linear baseline,
availability of code, weights and data, preprocessing; attribution methods, level, biomarker
claims, reliability tests; physiology recording and correction, motion handling, global signal
regression, arousal control, TR, frequency band, tractography inputs and filtering.

**Extraction stages:** The form is piloted on 10 included studies, then frozen before the
remaining extractions.

**Extractor instructions:** The frozen extraction prompt `protocol/extraction_prompt.md`, with
controlled vocabularies and JSON output.

**Extractor masking:** Partial masking. The extractors are three large language models that
receive only the frozen extraction prompt (`protocol/extraction_prompt.md`). The prompt names the
review topic and defines each field with controlled vocabularies, including the rule to keep "not
reported" apart from "no", but it does not state the research questions, any expected results, or
how the extracted fields will be synthesised; no hypotheses are pre-specified. Each model extracts
from the full text in a fresh context, without the other models' answers or the screening votes.
The author, who resolves remaining conflicts from verbatim quotes checked against the text, knows
the research questions and is not masked.

**Extraction reliability:** Two models extract independently; coded fields are compared exactly,
list fields as sets (label-wise majority), counts within 10 % and sizes within 25 %.

**Extraction reconciliation procedure:** Only disputed fields are extracted by the third model and
settled by majority; single-valued fields with three different values are resolved by the author
from verbatim quotes checked against the text (LLM judge with audit if more than 150 conflicts
remain).

**Extraction procedure justification:** Independent double extraction with arbitration, as in
standard systematic-review practice; quotes checked against the text guard against unsupported
answers.

**Data management and sharing:** Extraction votes and resolved values are public in the
repository; subscriber full texts are never committed or redistributed.

**Miscellaneous extraction details:** Every BOLD item separates "no" from "not reported". Text
beyond 60,000 characters and supplements are not read, so items are coded "not reported in the
main text"; the author checks the supplements of 30 random included studies for the BOLD items
and the preprocessing pipeline. Whether a dataset offers physiological recordings is coded once
per dataset in `protocol/datasets.yml`.

## Synthesis and quality assessment

**Planned data transformations:** None beyond coding. Reported performance is extracted as given
(accuracy, balanced accuracy, AUC, sensitivity and specificity, correlation, mean absolute error)
with the evaluation set it refers to.

**Missing data:** Missing items are recorded as missing, not imputed; "not reported" is a category
of its own. Authors are not contacted in the first version.

**Data validation:** Controlled vocabularies; automatic check of quotes against the text; author
resolution of conflicts; author audit of 20 % of judge decisions.

**Quality assessment:** Seven-domain risk of bias with pre-specified criteria (`PROTOCOL.md` §9):
D1 leakage and validation design, D2 sample size and class balance, D3 confounding, D4 BOLD
measurement validity, D5 generalisation, D6 attribution reliability, D7 transparency.

**Synthesis plan:** Evidence maps (architecture × task, foundation model × downstream task,
dataset × condition, trends by year); proportions with 95 % CIs for BOLD items and attribution
reliability tests, overall, by year and by dataset; validation rigour against reported
performance; foundation-model pretraining scale against gains. No meta-analysis or vote counting.

**Criteria for conclusions / inference criteria:** Descriptive: proportions with Wilson 95 % CIs.
The certainty of each synthesis statement is rated high, moderate or low from the number of
independent studies and datasets supporting it, their consistency, and the D1, D4 and D5 ratings.

**Synthesist blinding:** None; the synthesis is computed from coded data.

**Synthesis reliability:** The synthesis is computed by code from the stored decisions and
extraction data; code and data are public, so every figure can be regenerated.

**Synthesis reconciliation procedure:** Not applicable.

**Publication bias analyses:** Small-study effects are examined by plotting reported accuracy
against evaluation-set size; preprint-only and peer-reviewed findings are compared.

**Sensitivity analyses / robustness checks:** Syntheses repeated without abstract-only studies and
without studies rated high risk in D1.

**Synthesis procedure justification:** Tasks, datasets and metrics are too heterogeneous for
pooling; evidence maps and proportions answer the descriptive questions.

**Synthesis data management and sharing:** Each update produces a dated snapshot
(`data/snapshots/DATE/`), an updated PRISMA flow and a change-log entry on the website; all are
public.

**Miscellaneous synthesis details:** Living updates: monthly searches, screening and extraction of
new records with the frozen prompts; each update is reviewed before merging; protocol changes are
logged amendments. The manuscript is re-versioned when the synthesis changes materially.
