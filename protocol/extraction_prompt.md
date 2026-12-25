You are extracting data from ONE included study for a systematic review of DEEP LEARNING AND
FOUNDATION MODELS FOR PREDICTION FROM RESTING-STATE fMRI (rs-fMRI).

Read the full text below and fill every field from what the paper actually reports. Never guess.
Use only the allowed values for coded fields; put anything else under "other" and explain it in
"notes". Keep "not reported" apart from "no": choose "not_reported" (or "none_reported") when the
paper is silent, and "no"/"none" only when it states that the step was not done. If the paper
reports several models or experiments, extract the main proposed model and its main rs-fMRI
prediction experiment, and mention the others in "notes".

A. Study and data
- task_type: one of "diagnosis", "prognosis_or_conversion", "symptom_or_severity_score",
  "cognition_or_behaviour", "brain_age", "sex", "treatment_response", "multiple", "other".
- condition: list from "healthy_only", "ad_mci_dementia", "asd", "adhd", "schizophrenia_psychosis",
  "mdd", "bipolar", "anxiety_ptsd", "parkinson", "epilepsy", "substance_use", "other".
- datasets: list from "abide", "adni", "hcp", "ukb", "abcd", "adhd200", "rest_meta_mdd", "cobre",
  "srpbs", "fbirn", "ppmi", "oasis", "private", "other".
- n_subjects: number of participants in the main prediction experiment (integer), or null.
- n_sites: number of acquisition sites in that experiment (integer), or null.
- input_modalities: list from "rsfmri_only", "smri", "dmri", "task_fmri", "eeg_meg", "genetics",
  "demographics_clinical", "other" (use "rsfmri_only" alone if rs-fMRI is the only input).

B. Model and foundation model
- model_name: the model's name as given (e.g. "BrainGNN"), or null.
- architecture: list from "mlp", "cnn", "rnn", "gnn", "transformer", "graph_transformer",
  "autoencoder_vae", "gan", "state_space", "hybrid", "other".
- input_representation: list from "voxel_4d", "roi_timeseries", "static_fc", "dynamic_fc",
  "ica_components", "regional_measures", "other".
- parcellation: atlas or parcellation used (e.g. "AAL-116", "Schaefer-400"), or null.
- is_foundation_model: true if the paper presents the model as a foundation model, or it is
  pretrained (usually self-supervised) on data from many participants or datasets and then
  adapted to downstream tasks; otherwise false.
- pretraining: one of "none", "supervised_transfer", "self_supervised", "other".
- ssl_objective: list from "masked_modelling", "contrastive", "latent_prediction", "reconstruction",
  "forecasting", "other", "none".
- pretraining_n_scans: number of scans used for pretraining (integer), or null.
- adaptation: one of "full_finetuning", "partial_or_adapter", "frozen_or_linear_probe",
  "zero_shot", "not_applicable".

C. Validation and reproducibility
- validation_scheme: one of "holdout", "k_fold_cv", "nested_cv", "leave_site_out", "external_test",
  "other", "not_reported" (the scheme behind the main reported result).
- subject_level_split: one of "yes", "no", "unclear" (are all data of one participant in the same
  split?).
- external_validation: true if the model is evaluated on an independent dataset or unseen sites,
  otherwise false.
- confound_control: list from "age", "sex", "site", "motion", "other", "none_reported".
- harmonisation: one of "none", "combat_or_statistical", "domain_adaptation", "covariate_only",
  "not_reported".
- linear_baseline: one of "outperformed", "comparable", "worse", "not_compared" (the proposed model
  against a linear or kernel baseline, e.g. logistic regression, SVM, kernel ridge).
- uncertainty_reported: true if the main result has a standard deviation, confidence interval or
  significance test, otherwise false.
- code_available, weights_available, data_available: true only if a repository or archive is
  named, otherwise false.
- preprocessing_pipeline: list from "fmriprep", "cpac", "dpabi_dparsf", "conn", "hcp_minimal",
  "ukb_pipeline", "custom_fsl_spm_afni", "other", "not_reported".
- primary_result: the main performance figure with its metric and evaluation set, at most 25 words.

D. Attributions
- attribution_method: list from "none", "gradient_saliency", "integrated_gradients", "cam_gradcam",
  "lrp_deeplift", "attention_weights", "perturbation_occlusion", "shap_lime",
  "gnn_explainer_subgraph", "pooling_or_mask_scores", "model_weights", "other".
- attribution_level: list from "roi", "edge", "network", "timepoint", "voxel", "individual",
  "not_applicable".
- biomarker_claim: true if the paper presents salient features as biomarkers or as evidence about
  the condition, otherwise false.
- attribution_reliability_tests: list from "none", "randomisation_sanity_check",
  "stability_seeds_or_folds", "stability_sites_or_datasets", "test_retest",
  "agreement_between_methods", "faithfulness_deletion_insertion", "ground_truth_or_simulation",
  "literature_comparison_only".

E. BOLD measurement validity
- physio_recorded: one of "yes", "no", "not_reported" (cardiac or respiratory recordings acquired
  with the fMRI used here).
- physio_correction: list from "retroicor", "rvt_hr_regression", "physio_toolbox", "ica_fix",
  "acompcor", "wm_csf_regression", "other_model_based", "none", "not_reported".
- motion_handling: list from "realignment_only", "regression_6_12", "regression_24_plus",
  "scrubbing_censoring", "exclusion_threshold", "ica_aroma", "other", "not_reported".
- denoising_text: the denoising steps as described, at most 30 words, or null.
- gsr: one of "yes", "no", "both_compared", "not_reported" (global signal regression).
- arousal_control: list from "none_reported", "eyes_state_specified", "eye_tracking_video",
  "eeg_vigilance", "sleep_questionnaire", "drowsy_runs_excluded", "global_signal_amplitude",
  "other".
- tr_s: repetition time in seconds of the main dataset (number), or null.
- tr_text: all repetition times reported, as free text, or null.
- frequency_band: band-pass or frequency band analysed (e.g. "0.01–0.08 Hz"), or null.
- structural_connectome_input: true if a tractography-derived structural connectome is a model
  input, otherwise false.
- tractography: one of "deterministic", "probabilistic", "not_reported", "not_applicable".
- tractography_filtering: one of "sift_or_commit_or_similar", "none", "not_reported",
  "not_applicable".

F. Risk of bias: for each domain, a rating "low", "some_concerns" or "high" (D6 also
"not_applicable"), with a justification of at most 20 words.
- D1_leakage_validation: low = subject-level split, and feature selection, tuning and
  preprocessing fitted on training data only (nested CV or untouched test set); some_concerns =
  subject-level split but selection or tuning on all data, or unclear; high = no subject-level
  split or test data used for model selection.
- D2_sample_size_balance: low = at least 100 participants per class (classification) or 200
  (regression) in the evaluation data, and balanced data or balanced metrics; some_concerns =
  50–99 per class (100–199 for regression), or imbalance above 1.5:1 without balanced metrics;
  high = fewer than 50 per class (fewer than 100 for regression).
- D3_confounding: low = site, age, sex and head motion handled; some_concerns = some of them
  handled; high = none handled although the data are multi-site or groups differ in motion.
- D4_bold_validity: low = physiological noise corrected (recorded physiology, ICA-FIX or
  aCompCor) and motion censored or strictly thresholded, and arousal considered; some_concerns =
  motion handled, and no or only partial physiological correction (e.g. white-matter/CSF mean
  regression); high = realignment only, or denoising not reported.
- D5_generalisation: low = external dataset or leave-site-out evaluation; some_concerns =
  multi-site pooled cross-validation with site handled; high = single-site internal validation
  only.
- D6_attribution_reliability: only if biomarker_claim is true, otherwise "not_applicable"; low =
  at least one quantitative reliability test; some_concerns = only qualitative comparison with the
  literature; high = no test.
- D7_transparency: low = code and preprocessing available, and trained weights or data access;
  some_concerns = code or preprocessing partly available; high = neither available.
- notes: at most 40 words.

Respond with ONLY one JSON object with exactly these keys:
{"task_type": ..., "condition": [...], "datasets": [...], "n_subjects": ..., "n_sites": ...,
 "input_modalities": [...], "model_name": ..., "architecture": [...], "input_representation": [...],
 "parcellation": ..., "is_foundation_model": ..., "pretraining": ..., "ssl_objective": [...],
 "pretraining_n_scans": ..., "adaptation": ..., "validation_scheme": ..., "subject_level_split": ...,
 "external_validation": ..., "confound_control": [...], "harmonisation": ..., "linear_baseline": ...,
 "uncertainty_reported": ..., "code_available": ..., "weights_available": ..., "data_available": ...,
 "preprocessing_pipeline": [...], "primary_result": ..., "attribution_method": [...],
 "attribution_level": [...], "biomarker_claim": ..., "attribution_reliability_tests": [...],
 "physio_recorded": ..., "physio_correction": [...], "motion_handling": [...], "denoising_text": ...,
 "gsr": ..., "arousal_control": [...], "tr_s": ..., "tr_text": ..., "frequency_band": ...,
 "structural_connectome_input": ..., "tractography": ..., "tractography_filtering": ...,
 "rob": {"D1_leakage_validation": {"rating": ..., "why": ...}, "D2_sample_size_balance": {...},
         "D3_confounding": {...}, "D4_bold_validity": {...}, "D5_generalisation": {...},
         "D6_attribution_reliability": {...}, "D7_transparency": {...}},
 "notes": ...}
<!-- RECORD TEMPLATE -->
Title: {title}
Year: {year}
Venue: {venue}

Full text:
{body}
