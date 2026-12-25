# Eligibility criteria (PICO)

Status: **DRAFT** (scope decided 2026-12-25; freezes with the protocol).

| Element | Definition |
|---|---|
| **Population** | Humans of any age or health status (healthy participants included) scanned with resting-state functional MRI (rs-fMRI). |
| **Index method** | A deep-learning model or a foundation model whose input includes rs-fMRI-derived data: voxel-wise 4D data, ROI time series, static or dynamic functional connectivity, ICA components, or regional measures (e.g. ALFF, ReHo), alone or together with other modalities. |
| **Comparator** | Optional: classical machine learning, linear models, other deep-learning models, or the same model without pretraining. |
| **Outcome** | A quantitative individual-level prediction (diagnosis, prognosis, symptom or cognitive score, behaviour, brain age, sex, treatment response) evaluated on held-out data (cross-validation, a held-out test set or an external set). Secondary: feature attributions ("biomarkers") and any test of their reliability. |
| **Study design** | Primary research: journal articles, conference papers with results, and preprints. |

## Inclusion

- I1 Human participants; resting-state fMRI is an input of the predictive model (alone or with other data).
- I2 The predictive model is a deep-learning model (a neural network with hidden layers trained on
  the data, e.g. MLP, CNN, RNN/LSTM, GNN, transformer, autoencoder) or a foundation model
  (pretrained at scale, usually self-supervised, then adapted to downstream tasks).
- I3 Individual-level prediction of a phenotype, evaluated on data not used for training.
- I4 Primary research article, conference paper with results, or preprint.
- I5 English; any publication date (database inception to the run date).

## Exclusion (codes listed in order of precedence)

When several apply, the record is assigned the first applicable code, so the PRISMA flow
reports exactly one reason per excluded report.

- **E1** Not primary research: reviews, surveys, editorials, perspectives, protocols, theses
  duplicating an article, abstracts without results, dataset or software papers without
  prediction results. (Reviews are mined for citation chasing.)
- **E2** Not human resting-state fMRI: animal studies, simulation only, task-fMRI or
  naturalistic (movie) fMRI only, EEG/MEG/fNIRS only, structural or diffusion MRI only.
- **E3** No deep-learning or foundation model in the prediction: classical machine learning or
  statistics only, or deep learning used only for preprocessing (e.g. segmentation, denoising)
  before a non-deep-learning predictor.
- **E4** No individual-level prediction evaluated on held-out data: group-level analyses,
  network discovery, signal reconstruction or forecasting only, stimulus decoding, or
  performance reported on the training data only.
- **E5** Not in English.

## Edge rules

1. A foundation model pretrained on task and rest data qualifies if at least one downstream
   prediction uses rs-fMRI.
2. Multimodal studies qualify if rs-fMRI is one of the model's inputs.
3. Brain-age and sex prediction count as individual-level prediction.
4. Benchmark papers qualify if they train and evaluate models on rs-fMRI prediction tasks.
5. At title/abstract, a plausibly eligible record whose abstract does not settle I3 is included,
   and the full text decides.

## Decisions taken (2026-12-25)

1. Review type: a PRISMA 2020 systematic review, not a scoping review; evidence maps cover the
   descriptive objectives.
2. Dates: database inception to the run date.
3. Sources: OpenAlex, PubMed, arXiv, bioRxiv and medRxiv (Europe PMC), Crossref, IEEE Xplore and
   HAL; NASA ADS dropped (see `PROTOCOL.md` §4).
4. Reviewers: a panel of three LLMs served by Blablador (Jülich Supercomputing Centre), see
   `PROTOCOL.md` §6.
