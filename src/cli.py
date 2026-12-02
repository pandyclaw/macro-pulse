"""CLI interface for macro-pulse.

Usage:
    macro-pulse ingest           # Fetch all FRED series
    macro-pulse regime           # Classify current regime
    macro-pulse dashboard        # Show latest values + regime
"""

from __future__ import annotations

import click
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from src.ingest import SERIES, ingest_all, query_latest
from src.regime import Regime, classify_regime

console = Console()

REGIME_COLORS = {
    Regime.EXPANSION: "green",
    Regime.LATE_CYCLE: "yellow",
    Regime.CONTRACTION: "red",
    Regime.RECOVERY: "blue",
}


@click.group()
def main():
    """Macro regime monitor — FRED data pipeline with regime classification."""
    pass


@main.command()
@click.option("--start", default="2000-01-01", help="Start date for data fetch")
def ingest(start: str):
    """Fetch all FRED series and store in DuckDB."""
    console.print("[blue]Fetching FRED series...[/blue]")

    results = ingest_all(start=start)

    table = Table(show_header=True, header_style="bold")
    table.add_column("Series", style="bold")
    table.add_column("Name")
    table.add_column("Rows", justify="right")
    table.add_column("Status")

    for series_id, count in results.items():
        name = SERIES.get(series_id, "")
        if count > 0:
            table.add_row(series_id, name, str(count), "[green]OK[/green]")
        elif count == 0:
            table.add_row(series_id, name, "0", "[yellow]Empty[/yellow]")
        else:
            table.add_row(series_id, name, "—", "[red]Error[/red]")

    console.print(table)
    total = sum(c for c in results.values() if c > 0)
    console.print(f"\n[green]{total:,} total observations stored in data/macro.duckdb[/green]")


@main.command()
def regime():
    """Classify the current macro regime."""
    assessment = classify_regime()
    color = REGIME_COLORS[assessment.regime]

    console.print(
        Panel(
            f"[bold {color}]{assessment.regime.value.upper()}[/bold {color}]\n\n"
            f"Composite score: {assessment.composite_score:+.2f}\n"
            f"Assessment date: {assessment.assessment_date}\n\n"
            f"[dim]{assessment.summary}[/dim]",
            title="Macro Regime",
            border_style=color,
        )
    )

    table = Table(show_header=True, header_style="bold")
    table.add_column("Signal")
    table.add_column("Value", justify="right")
    table.add_column("Score", justify="right")
    table.add_column("Weight", justify="right")

    signals = [
        ("Yield Curve (10Y-2Y)", assessment.yield_curve_value, assessment.yield_curve_signal, 0.4),
        ("Unemployment Trend", assessment.unemployment_value, assessment.unemployment_signal, 0.3),
        ("ISM Manufacturing", assessment.ism_value, assessment.ism_signal, 0.3),
    ]

    for name, value, signal, weight in signals:
        val_str = f"{value:.2f}" if value is not None else "N/A"
        sig_color = "green" if signal > 0 else "red" if signal < 0 else "dim"
        table.add_row(
            name,
            val_str,
            f"[{sig_color}]{signal:+.2f}[/{sig_color}]",
            f"{weight:.0%}",
        )

    console.print(table)


@main.command()
def dashboard():
    """Show latest values for all series + regime classification."""
    latest = query_latest()

    if not latest:
        console.print("[red]No data. Run `macro-pulse ingest` first.[/red]")
        return

    table = Table(title="Macro Dashboard", show_header=True, header_style="bold")
    table.add_column("Series")
    table.add_column("Name")
    table.add_column("Latest", justify="right")
    table.add_column("Date", style="dim")

    for row in latest:
        table.add_row(row["series_id"], row["name"], f"{row['value']:.2f}", row["date"])

    console.print(table)
    console.print()

    # Regime classification
    try:
        assessment = classify_regime()
        color = REGIME_COLORS[assessment.regime]
        console.print(
            f"Regime: [bold {color}]{assessment.regime.value}[/bold {color}] "
            f"(score: {assessment.composite_score:+.2f})"
        )
    except Exception:
        console.print("[dim]Run `macro-pulse ingest` to enable regime classification.[/dim]")


if __name__ == "__main__":
    main()
