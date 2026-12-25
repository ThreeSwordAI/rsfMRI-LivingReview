from amlr.fetch import crossref_subqueries
from amlr.search import SYNTAX, load_concepts, matches, methods, pubmed_title_query, render, render_arxiv, render_ieee

C = load_concepts()


def test_local_matcher_follows_boolean_logic():
    # rs-fMRI AND method
    assert matches(C, "Deep learning classification of autism from resting-state fMRI")
    assert matches(C, "A graph neural network on resting state functional connectivity predicts age")
    # fMRI AND connectivity AND method, without the word "resting"
    assert matches(C, "A graph transformer-based foundation model for brain functional connectivity network from fMRI")
    # Dataset names instead of the modality, and "functional neuroimaging" (pilot 1 misses)
    assert matches(C, "Graph convolutional networks predict autism on the ABIDE database")
    assert matches(C, "Functional connectivity from functional neuroimaging; graph neural networks on the brain connectome")
    # Composite phrases alone
    assert matches(C, "BrainLM: A foundation model for brain activity recordings")
    # No method, no fMRI, or fMRI without connectivity or rest
    assert not matches(C, "Resting-state fMRI connectivity differs between patients and controls")
    assert not matches(C, "Deep learning for EEG seizure detection")
    assert not matches(C, "Convolutional neural networks decode visual stimuli from task fMRI")
    # Spelling variants and plurals are matched; truncation works on the last word only.
    assert matches(C, "Pre-trained transformers on rs-fMRI")
    assert matches(C, "Autoencoders learn functional connectomes")


def test_renderers_respect_source_truncation_rules():
    oa = render(C, SYNTAX["openalex"])
    assert "*" not in oa  # OpenAlex has no truncation operator
    pm = render(C, SYNTAX["pubmed"])
    assert '"resting state network*"[tiab]' in pm  # PubMed truncates inside phrases
    ax = render(C, SYNTAX["arxiv"])
    assert "ti:transformer*" in ax and 'ti:"resting state network"' in ax
    assert "ads" not in SYNTAX  # NASA ADS dropped (PROTOCOL.md section 4)
    # Engines that split at hyphens get one spelling; PubMed keeps both.
    assert '"resting-state fMRI"' not in oa and '"resting state fMRI"' in oa
    assert '"resting-state fMRI"[tiab]' in pm and '"resting state fMRI"[tiab]' in pm


def test_arxiv_subqueries_stay_within_what_the_api_accepts():
    # The original review's working arXiv query: 2,993 characters, nesting depth 3.
    qs = render_arxiv(C)
    assert len(qs) == 4
    for q in qs:
        depth = max(q[:i].count("(") - q[:i].count(")") for i in range(len(q) + 1))
        assert len(q) < 2993 and depth <= 3
    assert all(t in " ".join(qs) for t in ('ti:"resting state fMRI"', "ti:BrainLM", 'ti:"functional connectivity"'))


def test_ieee_queries_stay_within_limits():
    qs = render_ieee(C)
    assert len(qs) == 4 and all(q.count("*") == 0 for q in qs)
    assert '"Abstract":"resting-state fMRI"' in qs[0]


def test_crossref_subqueries_cover_combinations_and_phrases():
    sq = crossref_subqueries(C)
    assert "resting state fMRI deep learning" in sq
    assert "fMRI functional connectivity foundation model" in sq
    assert "BrainLM" in sq and "ABIDE deep learning" in sq
    keys = [" ".join(q.replace("-", " ").lower().split()) for q in sq]
    assert len(keys) == len(set(keys))  # hyphen and case variants are sent once
    assert len(sq) <= (len(C["rsfmri"]) + 1 + len(C["rs_datasets"])) * len(methods(C)) + len(C["composite_phrases"])


def test_pubmed_title_query_keeps_significant_words():
    q = pubmed_title_query("BrainGNN: Interpretable Brain Graph Neural Network for fMRI Analysis")
    assert q.startswith("BrainGNN[ti] AND Interpretable[ti]") and "for[ti]" not in q
