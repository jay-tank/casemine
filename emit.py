"""Assemble the golden set: run the pipeline and turn samples into GoldenCases."""

from __future__ import annotations

import json
from typing import List

from cluster import build_clusters, dedup, sample
from models import BuildResult, Cluster, GoldenCase, LogRecord

# Prefix on every seeded expected value, so a human can grep for what still
# needs review and no seeded answer is ever mistaken for verified ground truth.
REVIEW_FLAG = "REVIEW"


def _case_id(prefix: str, n: int) -> str:
    return f"{prefix}-{n:04d}"


def build(
    records: List[LogRecord],
    per_cluster: int,
    max_cases: int,
    min_cluster_size: int,
    near_threshold: float = 0.9,
    id_prefix: str = "case",
) -> BuildResult:
    """Run normalize -> dedup -> cluster -> sample and build the golden set."""
    logs_in = len(records)
    kept, removed = dedup(records, near_threshold=near_threshold)
    clusters, clusters_found = build_clusters(kept, min_cluster_size=min_cluster_size)
    chosen = sample(clusters, per_cluster=per_cluster, max_cases=max_cases)

    size_by_template = {c.template: c.size for c in clusters}
    cases: List[GoldenCase] = []
    for n, rec in enumerate(chosen, start=1):
        cases.append(
            GoldenCase(
                id=_case_id(id_prefix, n),
                prompt=rec.prompt,
                expected=rec.response,
                assertions=[],
                review=REVIEW_FLAG,
                template=rec.template,
                cluster_size=size_by_template.get(rec.template, rec.frequency),
                frequency=rec.frequency,
            )
        )

    return BuildResult(
        cases=cases,
        logs_in=logs_in,
        usable=logs_in,
        duplicates_removed=removed,
        clusters_found=clusters_found,
        clusters_kept=len(clusters),
        params={
            "per_cluster": per_cluster,
            "max_cases": max_cases,
            "min_cluster_size": min_cluster_size,
            "near_threshold": near_threshold,
        },
    )


def case_to_dict(case: GoldenCase, fmt: str) -> dict:
    """Serialize one case. `goldrun` = minimal runner schema; `jsonl` = + provenance."""
    base = {
        "id": case.id,
        "prompt": case.prompt,
        "expected": case.expected,
        "assertions": case.assertions,
        "review": case.review,
    }
    if fmt == "jsonl":
        base.update(
            {
                "template": case.template,
                "cluster_size": case.cluster_size,
                "frequency": case.frequency,
            }
        )
    return base


def emit_goldenset(result: BuildResult, fmt: str) -> str:
    """Render the golden set as JSONL text (one case per line)."""
    lines = [json.dumps(case_to_dict(c, fmt), ensure_ascii=False) for c in result.cases]
    return "\n".join(lines) + ("\n" if lines else "")
