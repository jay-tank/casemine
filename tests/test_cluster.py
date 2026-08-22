import os

from cluster import build_clusters, dedup
from emit import build
from loader import load

FIX = os.path.join(os.path.dirname(__file__), "fixtures", "logs.jsonl")


def _records():
    return load(FIX)


def test_loader_reads_prompts_and_messages():
    recs = _records()
    # 10 records in the file, all have a usable prompt (incl. the messages[] one).
    assert len(recs) == 10
    assert any("Translate" in r.prompt for r in recs)


def test_exact_duplicate_is_removed_but_distinct_members_are_kept():
    kept, removed = dedup(_records())
    # Exactly one exact-duplicate record (the repeated ORD-8842 summary) collapses.
    assert removed == 1
    assert len(kept) == 9


def test_templates_cluster_and_small_clusters_drop():
    kept, removed = dedup(_records())
    clusters, found = build_clusters(kept, min_cluster_size=2)
    assert found == 3  # summary, translate, and the singleton qa template
    templates = {c.template for c in clusters}
    assert len(clusters) == 2  # the singleton "capital of France" is dropped
    # The summary cluster has 5 distinct members (6 occurrences incl. the dup).
    summary = max(clusters, key=lambda c: c.distinct)
    assert summary.distinct == 5
    assert summary.size == 6
    assert not any("capital" in t for t in templates)


def test_per_cluster_and_max_cases_sampling():
    recs = _records()
    result = build(recs, per_cluster=2, max_cases=100, min_cluster_size=2)
    # 2 clusters kept, up to 2 per cluster -> 4 representative cases.
    assert result.clusters_kept == 2
    assert len(result.cases) == 4
    assert result.duplicates_removed == 1

    capped = build(recs, per_cluster=2, max_cases=3, min_cluster_size=2)
    assert len(capped.cases) == 3  # global cap honored
