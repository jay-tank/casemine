"""Data structures shared by the loader, normalizer, clustering core, emitter and CLI."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List


@dataclass
class LogRecord:
    """One production LLM interaction read from the input logs."""

    index: int
    prompt: str  # the user prompt text used for normalization + emission
    response: str  # the logged model response (seeds `expected`, flagged REVIEW)
    meta: Dict[str, Any] = field(default_factory=dict)
    template: str = ""  # normalized prompt template (filled by the normalizer)
    frequency: int = 1  # how many near-duplicate records collapsed into this one


@dataclass
class Cluster:
    """A group of deduped records that share one normalized prompt template."""

    template: str
    records: List[LogRecord] = field(default_factory=list)

    @property
    def size(self) -> int:
        """Total occurrences (sum of frequencies), not just distinct members."""
        return sum(r.frequency for r in self.records)

    @property
    def distinct(self) -> int:
        return len(self.records)


@dataclass
class GoldenCase:
    """One emitted eval case, ready to feed an eval runner such as goldrun."""

    id: str
    prompt: str  # the ORIGINAL prompt, verbatim
    expected: str  # seeded from the logged response — MUST be human-reviewed
    assertions: List[Any] = field(default_factory=list)
    review: str = "REVIEW"  # flag: `expected` is a suggestion, not ground truth
    template: str = ""
    cluster_size: int = 0
    frequency: int = 1


@dataclass
class BuildResult:
    """The full run: emitted golden set plus summary counters."""

    cases: List[GoldenCase] = field(default_factory=list)
    logs_in: int = 0
    usable: int = 0
    duplicates_removed: int = 0
    clusters_found: int = 0
    clusters_kept: int = 0
    params: Dict[str, Any] = field(default_factory=dict)

    @property
    def dedup_ratio(self) -> float:
        """Fraction of usable records that were near/exact duplicates."""
        if self.usable <= 0:
            return 0.0
        return self.duplicates_removed / self.usable
