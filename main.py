#!/usr/bin/env python3
"""Hotel AI Positioning Analyzer — Interfaccia CLI principale."""

import asyncio
from datetime import datetime
from pathlib import Path

import typer
from dotenv import load_dotenv
from rich.console import Console
from rich.panel import Panel
from rich.progress import BarColumn, Progress, SpinnerColumn, TaskProgressColumn, TextColumn, TimeElapsedColumn
from rich.table import Table

load_dotenv()

from src.config_loader import ConfigLoader
from src.export.excel_builder import ExcelReportBuilder
from src.logger import AuditLogger
from src.models.report import ExcelReportConfig
from src.orchestrator import AnalysisOrchestrator

app = typer.Typer(
    name="hotel-ai",
    help="Analizza il posizionamento del Relais Sant'Uffizio sulle piattaforme IA.",
    add_completion=False,
)
console = Console()

BANNER = """
[bold gold1]╔══════════════════════════════════════════════════════════╗[/]
[bold gold1]║    Analizzatore Posizionamento Hotel su Piattaforme IA   ║[/]
[bold gold1]║        A.Roma Lifestyle Hotel — Via G. Zoega 59, Roma    ║[/]
[bold gold1]╚══════════════════════════════════════════════════════════╝[/]
"""


@app.command("esegui")
def run_analysis(
    platforms: list[str] | None = typer.Option(
        None, "--piattaforma", "-p",
        help="Piattaforme da includere. Es: -p openai -p gemini -p ollama",
    ),
    categories: list[str] | None = typer.Option(
        None, "--categoria", "-c",
        help="Categorie di query. Es: -c direct_hotel -c area_queries",
    ),
    output: str = typer.Option("./reports", "--output", "-o", help="Cartella di output"),
    dry_run: bool = typer.Option(False, "--prova-secca", help="Mostra il piano senza chiamare le API"),
    config_dir: str = typer.Option("./config", "--config", help="Cartella di configurazione"),
    no_excel: bool = typer.Option(False, "--solo-json", help="Esporta solo JSON, senza Excel"),
    verbose: bool = typer.Option(False, "--verboso", "-v", help="Log dettagliato"),
    modello: str | None = typer.Option(None, "--modello", "-m", help="Override modello per la piattaforma selezionata (es: 'openai/gpt-4o')"),
) -> None:
    """Esegue l'analisi completa del posizionamento sulle piattaforme IA."""
    console.print(BANNER)

    loader = ConfigLoader(
        settings_path=f"{config_dir}/settings.yaml",
        queries_path=f"{config_dir}/queries.yaml",
        competitors_path=f"{config_dir}/competitors.yaml",
    )
    settings = loader.load_settings()
    queries = loader.load_queries()
    competitors = loader.load_competitors()

    audit_log = AuditLogger(
        log_level="DEBUG" if verbose else settings.get("app", {}).get("log_level", "INFO"),
        logs_dir="./logs",
    )

    orchestrator = AnalysisOrchestrator(settings, queries, competitors, audit_log)
    _stampa_riepilogo(settings, queries, platforms, categories, dry_run)

    if not dry_run:
        if not typer.confirm("\nConfermare l'esecuzione?", default=True):
            console.print("[yellow]Annullato.[/]")
            raise typer.Exit()

    # Build model_overrides dict if --modello is specified together with a single platform
    model_overrides: dict[str, str] | None = None
    if platforms and modello:
        model_overrides = {p: modello for p in platforms}

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TaskProgressColumn(),
        TimeElapsedColumn(),
        console=console,
        transient=False,
    ) as progress:
        result = asyncio.run(
            orchestrator.run(
                progress=progress,
                selected_platforms=platforms,
                selected_categories=categories,
                dry_run=dry_run,
                model_overrides=model_overrides,
            )
        )

    if dry_run:
        return

    report, all_raw, normalized, vis_scores, sent_scores, comp_analyses = result
    _stampa_risultati(report)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    Path(output).mkdir(parents=True, exist_ok=True)
    json_path = f"{output}/raw_{timestamp}.json"
    orchestrator._aggregator.export_to_json(report, all_raw, json_path)
    console.print(f"\n[dim]Backup JSON: {json_path}[/]")

    if not no_excel:
        excel_path = f"{output}/hotel_ai_posizionamento_{timestamp}.xlsx"
        excel_config = ExcelReportConfig(output_path=excel_path)
        builder = ExcelReportBuilder(excel_config)
        builder.build(report, all_raw, normalized, vis_scores, sent_scores, comp_analyses)
        saved_path = builder.save()
        console.print(f"\n[bold green]✓ Excel generato:[/] [link]{saved_path}[/link]")


@app.command("piattaforme")
def list_platforms() -> None:
    """Elenca le piattaforme disponibili e il loro stato di configurazione."""
    import os
    piattaforme = {
        "openai": "OPENAI_API_KEY",
        "anthropic": "ANTHROPIC_API_KEY",
        "gemini": "GOOGLE_API_KEY",
        "perplexity": "PERPLEXITY_API_KEY",
        "mistral": "MISTRAL_API_KEY",
        "copilot": "BING_SEARCH_API_KEY",
        "ollama": "(locale — nessuna API key)",
        "metaai": "(nessuna API ufficiale)",
    }
    table = Table(title="Piattaforme disponibili", show_header=True)
    table.add_column("Piattaforma", style="bold")
    table.add_column("Variabile d'ambiente")
    table.add_column("Stato")
    for name, env_var in piattaforme.items():
        configured = bool(os.getenv(env_var)) or env_var.startswith("(")
        stato = "[green]✓ Configurata[/]" if configured else "[red]✗ API key mancante[/]"
        table.add_row(name.capitalize(), env_var, stato)
    console.print(table)


@app.command("query")
def list_queries(
    categoria: str | None = typer.Option(None, "--categoria", "-c"),
    config_dir: str = typer.Option("./config", "--config"),
) -> None:
    """Elenca tutte le query configurate."""
    loader = ConfigLoader(queries_path=f"{config_dir}/queries.yaml")
    queries = loader.load_queries()
    if categoria:
        queries = [q for q in queries if q.category.value == categoria]

    table = Table(title=f"Query configurate ({len(queries)} totali)", show_header=True)
    table.add_column("ID", style="bold cyan", width=8)
    table.add_column("Categoria", width=22)
    table.add_column("Lingua", width=7)
    table.add_column("Testo della query", width=55)
    for q in queries:
        table.add_row(q.id, q.category.value, q.language, q.template)
    console.print(table)


@app.command("valida-config")
def validate_config(config_dir: str = typer.Option("./config", "--config")) -> None:
    """Valida i file di configurazione YAML."""
    loader = ConfigLoader(
        settings_path=f"{config_dir}/settings.yaml",
        queries_path=f"{config_dir}/queries.yaml",
        competitors_path=f"{config_dir}/competitors.yaml",
    )
    try:
        loader.validate_all()
        console.print("[bold green]✓ Configurazione valida.[/]")
    except ValueError as e:
        console.print(f"[bold red]✗ Errore:[/] {e}")
        raise typer.Exit(1)


@app.command("stima-costi")
def estimate_cost(config_dir: str = typer.Option("./config", "--config")) -> None:
    """Mostra il costo stimato prima di eseguire l'analisi."""
    loader = ConfigLoader(
        settings_path=f"{config_dir}/settings.yaml",
        queries_path=f"{config_dir}/queries.yaml",
        competitors_path=f"{config_dir}/competitors.yaml",
    )
    settings = loader.load_settings()
    queries = loader.load_queries()
    audit = AuditLogger()
    orch = AnalysisOrchestrator(settings, queries, [], audit)
    costs = orch.estimate_cost()

    table = Table(title=f"Costo stimato ({len(queries)} query)", show_header=True)
    table.add_column("Piattaforma", style="bold")
    table.add_column("USD stimato")
    for name, cost in costs.items():
        style = "bold green" if name == "TOTAL" else ""
        label = "TOTALE" if name == "TOTAL" else name
        table.add_row(label, f"${cost:.4f}", style=style)
    console.print(table)
    console.print("\n[dim]* Basato su modelli economici (gpt-4o-mini, claude-haiku, ollama gratuito)[/]")


def _stampa_riepilogo(settings, queries, platforms, categories, dry_run) -> None:
    hotel = settings.get("app", {}).get("target_hotel", {})
    n_queries = len([q for q in queries if not categories or q.category.value in (categories or [])])
    n_piattaforme = len(platforms) if platforms else "tutte"
    modalita = "[yellow]PROVA SECCA[/]" if dry_run else "[green]REALE[/]"
    console.print(Panel(
        f"[bold]Hotel:[/] {hotel.get('name')}\n"
        f"[bold]URL:[/] {hotel.get('url')}\n"
        f"[bold]Piattaforme:[/] {n_piattaforme}\n"
        f"[bold]Query:[/] {n_queries}\n"
        f"[bold]Modalità:[/] {modalita}",
        title="Configurazione dell'analisi",
        border_style="gold1",
    ))


def _stampa_risultati(report) -> None:
    table = Table(title="Risultati dell'Analisi", show_header=True)
    table.add_column("Piattaforma", style="bold")
    table.add_column("Visibilità %")
    table.add_column("Score medio")
    table.add_column("Sentimento")
    for ps in report.platform_scores:
        table.add_row(
            ps.platform.value.capitalize(),
            f"{ps.visibility_rate:.1%}",
            f"{ps.avg_visibility_score:.3f}",
            ps.dominant_sentiment.value,
        )
    console.print(table)
    console.print(
        f"\n[bold]Visibilità globale:[/] {report.global_visibility_rate:.1%}  |  "
        f"[bold]Migliore piattaforma:[/] {report.best_performing_platform}"
    )


if __name__ == "__main__":
    app()
