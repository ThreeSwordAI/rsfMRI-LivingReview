"""Calibration set: the seed papers as they appear in the deduplicated corpus (PROTOCOL.md §6).

`amlr seed-check` looks up every entry of protocol/search_strategies/seed_set.yml in
data/corpus.jsonl and writes the matched records to data/calibration.jsonl. The panel then
screens that file (`amlr screen-llm --stage title_abstract --corpus data/calibration.jsonl`);
every seed paper must be included before the pre-screening freeze.
"""

from __future__ import annotations

from pathlib import Path

import yaml

from .config import REPO_ROOT
from .dedup import canonical_doi, jaccard
from .storage import read_jsonl, rewrite_jsonl

SEED_SET = REPO_ROOT / "protocol" / "search_strategies" / "seed_set.yml"
CALIBRATION = REPO_ROOT / "data" / "calibration.jsonl"
TITLE_MATCH = 0.8  # Jaccard on title words; seeds without a DOI (arXiv-only) are found this way


def load_seeds(path: Path = SEED_SET) -> list[dict]:
    return (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("seed") or []


def find_seeds(corpus: list[dict], seeds: list[dict]) -> list[tuple[dict, dict | None, str]]:
    """(seed, matching corpus record or None, "doi" | "title" | "") for every seed."""

    by_doi: dict[str, dict] = {}
    for r in corpus:
        for d in [r.get("doi"), *(r.get("all_dois") or [])]:
            if key := canonical_doi(d):
                by_doi.setdefault(key, r)
    found = []
    for s in seeds:
        doi = canonical_doi(str(s["doi"])) if s.get("doi") else None
        if doi and doi in by_doi:
            found.append((s, by_doi[doi], "doi"))
            continue
        score, best = max(((jaccard(s["title"], r.get("title") or ""), i) for i, r in enumerate(corpus)),
                          default=(0.0, -1))
        found.append((s, corpus[best], "title") if score >= TITLE_MATCH else (s, None, ""))
    return found


def write_calibration(corpus_path: Path, out: Path = CALIBRATION,
                      seed_path: Path = SEED_SET) -> list[tuple[dict, dict | None, str]]:
    found = find_seeds(read_jsonl(corpus_path), load_seeds(seed_path))
    records = list({r["id"]: r for _, r, _ in found if r}.values())  # two seeds, one record: once
    out.parent.mkdir(parents=True, exist_ok=True)
    rewrite_jsonl(out, records)
    return found
