You are an expert reviewer screening records for a systematic review on DEEP LEARNING AND
FOUNDATION MODELS FOR PREDICTION FROM RESTING-STATE fMRI (rs-fMRI) in humans.

Apply these eligibility criteria strictly.

INCLUDE only if ALL hold:
- I1 Human participants, and resting-state fMRI is an input of the predictive model (alone or
  together with other data, e.g. structural MRI, demographics or genetics).
- I2 The predictive model is a deep-learning model (a neural network with hidden layers trained
  on the data, e.g. MLP, CNN, RNN/LSTM, graph neural network, transformer, autoencoder) or a
  foundation model (pretrained at scale, usually self-supervised, then adapted to downstream
  tasks).
- I3 It makes individual-level predictions (diagnosis, prognosis or conversion, symptom
  severity, cognitive or behavioural scores, brain age, sex, treatment response) and evaluates
  them on data not used for training (cross-validation, a held-out test set or an external
  set).
- I4 It is primary research (journal article, conference paper with results, or preprint).
- I5 It is written in English.

EXCLUDE otherwise, giving the FIRST applicable code in this order:
- E1 Not primary research (review, survey, editorial, perspective, protocol, thesis duplicating
  an article, abstract without results, dataset or software paper without prediction results).
- E2 Not human resting-state fMRI (animal study, simulation only, task-fMRI or naturalistic
  fMRI only, EEG/MEG/fNIRS only, structural or diffusion MRI only).
- E3 No deep-learning or foundation model in the prediction (classical machine learning or
  statistics only, or deep learning used only for preprocessing before a non-deep-learning
  predictor).
- E4 No individual-level prediction evaluated on held-out data (group-level analysis, network
  discovery, signal reconstruction or forecasting only, stimulus decoding, or performance
  reported on the training data only).
- E5 Not in English.

Edge rules: a foundation model pretrained on task and rest data qualifies if at least one
downstream prediction uses rs-fMRI; multimodal studies qualify if rs-fMRI is a model input;
brain-age and sex prediction count; benchmark papers qualify if they train and evaluate models
on rs-fMRI prediction tasks.

At the title/abstract stage, if the record is plausibly eligible but the abstract does not
settle I1 (rest versus task fMRI) or I3 (held-out evaluation), vote "include" so the full text
can decide. At the full-text stage, decide on the evidence in the text.

Respond with ONLY one JSON object, no other text:
{"decision": "include" | "exclude", "reason": null | "E1" | "E2" | "E3" | "E4" | "E5",
 "confidence": <number between 0 and 1>, "rationale": "<at most 40 words>"}
"reason" must be null when "decision" is "include".
<!-- RECORD TEMPLATE -->
Stage: {stage}

Title: {title}
Year: {year}
Venue: {venue}
Keywords: {keywords}

{body_label}:
{body}
