"""casemine CLI — build an LLM eval golden set from production interaction logs.

Reads LLM logs (JSONL), normalizes each prompt into a template (masking volatile
spans), dedups, clusters by template, samples representative cases per cluster,
and emits a golden set ready to feed an eval runner such as goldrun.

Exit codes:
  0  a golden set was built (one or more cases emitted)
  1  zero usable cases (no cluster met --min-cluster-size)
  2  usage error — bad arguments or unreadable/malformed input
"""

from __future__ import annotations

import argparse
import sys
from typing import List, Optional

__version__ = "0.1.0"

from emit import build, emit_goldenset
from loader import LoaderError, load
from render import render_summary, to_json


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="casemine",
        description="Build a deduped, clustered, representative LLM eval golden set "
        "from production interaction logs (JSONL). Offline, deterministic, no model, "
        "no network, no API key.",
    )
    parser.add_argument("logs", metavar="LOGS", help="Input LLM logs (JSONL/NDJSON or a JSON array)")
    parser.add_argument(
        "-o",
        "--output",
        metavar="PATH",
        help="Write the golden set here (default: stdout). The summary always goes to stderr.",
    )
    parser.add_argument(
        "--per-cluster",
        type=int,
        default=1,
        metavar="N",
        help="Representative cases to emit per cluster (default 1)",
    )
    parser.add_argument(
        "--max-cases",
        type=int,
        default=100,
        metavar="M",
        help="Cap on total cases emitted (default 100)",
    )
    parser.add_argument(
        "--min-cluster-size",
        type=int,
        default=2,
        metavar="K",
        help="Drop clusters with fewer than K occurrences (default 2)",
    )
    parser.add_argument(
        "--format",
        choices=("goldrun", "jsonl"),
        default="goldrun",
        help="Golden-set schema: 'goldrun' (minimal runner shape) or 'jsonl' (+ provenance). Default goldrun.",
    )
    parser.add_argument("--json", action="store_true", dest="as_json", help="Emit summary + cases as one JSON document")
    parser.add_argument("--no-color", action="store_true", help="Disable colored output")
    parser.add_argument("--version", action="version", version=f"casemine {__version__}")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.per_cluster < 1:
        print("Error: --per-cluster must be >= 1.", file=sys.stderr)
        return 2
    if args.max_cases < 1:
        print("Error: --max-cases must be >= 1.", file=sys.stderr)
        return 2
    if args.min_cluster_size < 1:
        print("Error: --min-cluster-size must be >= 1.", file=sys.stderr)
        return 2

    try:
        records = load(args.logs)
    except LoaderError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    result = build(
        records,
        per_cluster=args.per_cluster,
        max_cases=args.max_cases,
        min_cluster_size=args.min_cluster_size,
    )

    if args.as_json:
        # One JSON document (summary + cases) to stdout or the output file.
        payload = to_json(result, args.format)
        if args.output:
            with open(args.output, "w", encoding="utf-8") as fh:
                fh.write(payload + "\n")
        else:
            print(payload)
    else:
        goldenset = emit_goldenset(result, args.format)
        if args.output:
            with open(args.output, "w", encoding="utf-8") as fh:
                fh.write(goldenset)
        else:
            sys.stdout.write(goldenset)
        # Human summary never pollutes the golden set — it goes to stderr.
        sys.stderr.write(render_summary(result, color=not args.no_color))

    return 0 if result.cases else 1


if __name__ == "__main__":
    raise SystemExit(main())
