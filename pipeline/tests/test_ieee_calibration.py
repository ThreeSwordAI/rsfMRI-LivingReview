import csv
import json

from amlr import calibration, fetch

FIELDS = ["Document Title", "Authors", "Publication Title", "Publication Year", "Abstract", "DOI",
          "PDF Link", "Author Keywords", "IEEE Terms", "Document Identifier"]


def _export(path, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        for arnumber, title in rows:
            w.writerow({"Document Title": title, "Publication Year": "2024", "Abstract": "rs-fMRI and GNN",
                        "DOI": f"10.1109/X.{arnumber}", "Document Identifier": "IEEE Journals",
                        "PDF Link": f"https://ieeexplore.ieee.org/stamp/stamp.jsp?arnumber={arnumber}"})


def test_ieee_papers_found_by_several_queries_count_once(tmp_path):
    _export(tmp_path / "q1.csv", [("1", "BrainGB"), ("2", "Brain Network Transformer")])
    _export(tmp_path / "q2.csv", [("2", "Brain Network Transformer"), ("3", "BrainMass")])
    items = list(fetch._ieee_items(tmp_path))
    assert [r["id"] for r, _ in items] == ["ieee:1", "ieee:2", "ieee:3"]
    assert [raw["_export_files"] for _, raw in items] == [["q1.csv"], ["q1.csv", "q2.csv"], ["q2.csv"]]


def test_seed_check_finds_seeds_by_doi_or_title(tmp_path):
    corpus = [
        {"id": "doi:10.1/a", "doi": "10.1/A", "title": "BrainGNN: Interpretable Brain Graph Neural Network",
         "sources": ["openalex", "pubmed"]},
        {"id": "arxiv:2409.19407", "doi": None, "title": "Brain-JEPA: Brain Dynamics Foundation Model with "
         "Gradient Positioning and Spatiotemporal Masking", "sources": ["arxiv"]},
        {"id": "doi:10.1/c", "doi": "10.1/c", "title": "Brain Network Transformer for Alzheimer's disease staging"},
    ]
    seeds = [
        {"title": "BrainGNN: Interpretable Brain Graph Neural Network for fMRI Analysis", "doi": "https://doi.org/10.1/a"},
        {"title": "Brain-JEPA: Brain Dynamics Foundation Model with Gradient Positioning and Spatiotemporal Masking"},
        {"title": "Brain Network Transformer"},  # a longer, different title must not match
    ]
    found = calibration.find_seeds(corpus, seeds)
    assert [(rec or {}).get("id") for _, rec, _ in found] == ["doi:10.1/a", "arxiv:2409.19407", None]
    assert [how for _, _, how in found] == ["doi", "title", ""]

    corpus_path, seed_path, out = tmp_path / "corpus.jsonl", tmp_path / "seeds.yml", tmp_path / "cal.jsonl"
    corpus_path.write_text("".join(json.dumps(r) + "\n" for r in corpus), encoding="utf-8")
    seed_path.write_text("seed:\n" + "".join(f"  - title: \"{s['title']}\"\n" for s in seeds), encoding="utf-8")
    calibration.write_calibration(corpus_path, out, seed_path)
    assert [json.loads(line)["id"] for line in out.read_text(encoding="utf-8").splitlines()] == ["arxiv:2409.19407"]


def test_real_seed_set_loads():
    seeds = calibration.load_seeds()
    assert len(seeds) == 15 and all(s.get("title") for s in seeds)
