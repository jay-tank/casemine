"""Render the build summary to the terminal (rich) or as JSON."""

from __future__ import annotations

import io
import json

from emit import case_to_dict
from models import BuildResult


def to_json(result: BuildResult, fmt: str) -> str:
    """Full machine-readable payload: summary + the emitted golden set."""
    return json.dumps(
        {
            "summary": {
                "logs_in": result.logs_in,
                "usable": result.usable,
                "duplicates_removed": result.duplicates_removed,
                "dedup_ratio": round(result.dedup_ratio, 4),
                "clusters_found": result.clusters_found,
                "clusters_kept": result.clusters_kept,
                "cases_emitted": len(result.cases),
                "params": result.params,
            },
            "cases": [case_to_dict(c, fmt) for c in result.cases],
        },
        indent=2,
        ensure_ascii=False,
    )


def render_summary(result: BuildResult, color: bool = True) -> str:
    """A human summary of the run (the golden set itself goes to the output file)."""
    from rich.console import Console
    from rich.markup import escape
    from rich.table import Table

    console = Console(
        record=True, no_color=not color, width=100, force_terminal=color, file=io.StringIO()
    )

    console.print()
    table = Table(title=None, show_edge=False, header_style="bold", pad_edge=False)
    table.add_column("stage")
    table.add_column("value", justify="right")
    table.add_row("logs in", str(result.logs_in))
    table.add_row("duplicates removed", str(result.duplicates_removed))
    table.add_row("dedup ratio", f"{result.dedup_ratio:.1%}")
    table.add_row("clusters found", str(result.clusters_found))
    table.add_row(
        f"clusters kept (>= {result.params.get('min_cluster_size')})",
        str(result.clusters_kept),
    )
    table.add_row("[bold]cases emitted[/bold]", f"[bold]{len(result.cases)}[/bold]")
    console.print(table)

    if result.cases:
        console.print()
        console.print("[dim]templates represented:[/dim]")
        seen = []
        for c in result.cases:
            if c.template not in seen:
                seen.append(c.template)
        for tmpl in seen:
            n = sum(1 for c in result.cases if c.template == tmpl)
            preview = tmpl if len(tmpl) <= 70 else tmpl[:67] + "..."
            console.print(f"  [cyan]{escape(preview)}[/cyan] [dim]({n} case(s))[/dim]")

    if not result.cases:
        console.print(
            "\n[yellow]No usable cases: no cluster met "
            f"--min-cluster-size={result.params.get('min_cluster_size')}.[/yellow]"
        )
    else:
        console.print(
            "\n[dim]Every `expected` is seeded from a logged response and flagged "
            "REVIEW — verify before using as ground truth.[/dim]"
        )
    console.print()
    return console.export_text(styles=color)
