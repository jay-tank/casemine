"""The deterministic core: normalize -> dedup -> cluster -> sample.

Pure functions, no I/O, no network, no model. Given loaded LogRecords and the
build parameters, produce clusters of representative cases.
"""

from __future__ import annotations

import re
from typing import Dict, List, Set

from models import Cluster, LogRecord
from normalize import normalize

_TOKEN = re.compile(r"[A-Za-z0-9<>]+")


def _shingles(text: str, k: int = 3) -> Set[str]:
    """Word-level k-shingles of the (already normalized) text.

    Short texts fall back to their token set so they can still be compared.
    """
    tokens = _TOKEN.findall(text.lower())
    if len(tokens) < k:
        return set(tokens)
    return {" ".join(tokens[i : i + k]) for i in range(len(tokens) - k + 1)}


def _jaccard(a: Set[str], b: Set[str]) -> float:
    if not a and not b:
        return 1.0
    if not a or not b:
        return 0.0
    inter = len(a & b)
    union = len(a | b)
    return inter / union if union else 0.0


def dedup(records: List[LogRecord], near_threshold: float = 0.9) -> tuple[List[LogRecord], int]:
    """Collapse exact and near-duplicate prompts.

    Two records are duplicates when they share the same normalized template and
    their *original prompt* shingles overlap at/above `near_threshold` (exact
    duplicates trivially score 1.0). Note this is deliberately stricter than the
    template match used for clustering: prompts that are structurally identical
    but differ in their masked values (ids, numbers) are NOT duplicates — they
    are distinct members of the same cluster. The kept record's `frequency`
    counts how many records collapsed into it. Returns (kept, duplicates_removed).
    """
    for r in records:
        r.template = normalize(r.prompt)

    kept: List[LogRecord] = []
    kept_shingles: List[Set[str]] = []
    removed = 0

    for r in records:
        sh = _shingles(r.prompt.lower())
        match_idx = -1
        for i, other in enumerate(kept):
            if other.template != r.template:
                continue
            if _jaccard(sh, kept_shingles[i]) >= near_threshold:
                match_idx = i
                break
        if match_idx >= 0:
            kept[match_idx].frequency += 1
            removed += 1
        else:
            kept.append(r)
            kept_shingles.append(sh)
    return kept, removed


def _centrality(target: LogRecord, members: List[LogRecord]) -> float:
    """Mean shingle-Jaccard of `target` to the other cluster members."""
    if len(members) <= 1:
        return 1.0
    tsh = _shingles(target.prompt.lower())
    total = 0.0
    for m in members:
        if m is target:
            continue
        total += _jaccard(tsh, _shingles(m.prompt.lower()))
    return total / (len(members) - 1)


def build_clusters(records: List[LogRecord], min_cluster_size: int) -> tuple[List[Cluster], int]:
    """Group deduped records by template; drop clusters below `min_cluster_size`.

    Returns (kept_clusters, clusters_found_total). Members within each cluster are
    ordered by representativeness: frequency first, then centrality, then index —
    fully deterministic.
    """
    by_template: Dict[str, Cluster] = {}
    for r in records:
        by_template.setdefault(r.template, Cluster(template=r.template)).records.append(r)

    clusters_found = len(by_template)
    kept: List[Cluster] = []
    for cluster in by_template.values():
        if cluster.size < min_cluster_size:
            continue
        members = cluster.records
        cluster.records = sorted(
            members,
            key=lambda m: (-m.frequency, -_centrality(m, members), m.index),
        )
        kept.append(cluster)

    # Largest, most-populated clusters first (deterministic tie-break on template).
    kept.sort(key=lambda c: (-c.size, -c.distinct, c.template))
    return kept, clusters_found


def sample(clusters: List[Cluster], per_cluster: int, max_cases: int) -> List[LogRecord]:
    """Pick representatives: up to `per_cluster` per cluster, capped at `max_cases`.

    Round-robin across clusters so the global cap does not starve smaller
    clusters of representation.
    """
    if max_cases <= 0:
        return []
    picked: List[LogRecord] = []
    for rank in range(per_cluster):
        progressed = False
        for cluster in clusters:
            if rank < cluster.distinct:
                picked.append(cluster.records[rank])
                progressed = True
                if len(picked) >= max_cases:
                    return picked
        if not progressed:
            break
    return picked
