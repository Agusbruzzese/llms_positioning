from datetime import datetime, timezone
from pathlib import Path

import openpyxl
import pytest

from src.export.excel_builder import ExcelReportBuilder
from src.models.report import CompetitorAnalysis, ExcelReportConfig
from src.models.response import PlatformName
from src.models.scoring import (
    OverallReport,
    PlatformSummaryScore,
    SentimentLabel,
)


def _make_report() -> OverallReport:
    ps = PlatformSummaryScore(
        platform=PlatformName.OPENAI,
        total_queries=5,
        successful_queries=5,
        visibility_rate=0.6,
        avg_visibility_score=0.55,
        avg_sentiment_polarity=0.2,
        dominant_sentiment=SentimentLabel.POSITIVE,
        avg_position_in_list=2.5,
        competitor_co_occurrence_rate=0.3,
        top_competitors_mentioned=["Boscareto"],
    )
    return OverallReport(
        hotel_name="Relais Sant'Uffizio",
        report_date="2026-06-09 10:00 UTC",
        total_platforms=1,
        total_queries=5,
        global_visibility_rate=0.6,
        global_sentiment=SentimentLabel.POSITIVE,
        platform_scores=[ps],
        best_performing_platform="openai",
        worst_performing_platform="openai",
        top_area_keywords=[("piemonte", 3), ("langhe", 2)],
        recommendations=["[IMPORTANTE] Mejorar visibilidad en OpenAI."],
    )


def test_excel_builder_creates_file(tmp_path):
    report = _make_report()
    output = str(tmp_path / "test_report.xlsx")
    config = ExcelReportConfig(output_path=output)
    builder = ExcelReportBuilder(config)
    builder.build(report, [], [], [], [], [])
    saved = builder.save()
    assert Path(saved).exists()
    assert Path(saved).stat().st_size > 0


def test_excel_has_all_seven_sheets(tmp_path):
    report = _make_report()
    output = str(tmp_path / "test_report.xlsx")
    config = ExcelReportConfig(output_path=output)
    builder = ExcelReportBuilder(config)
    builder.build(report, [], [], [], [], [])
    builder.save()

    wb = openpyxl.load_workbook(output)
    expected = [
        "Dashboard Esecutivo", "Dettaglio Piattaforme", "Risultati Query",
        "Mappa Concorrenti", "Visibilità Area", "Analisi Sentimento", "Raccomandazioni"
    ]
    assert wb.sheetnames == expected


def test_executive_sheet_has_hotel_name(tmp_path):
    report = _make_report()
    output = str(tmp_path / "test_report.xlsx")
    config = ExcelReportConfig(output_path=output)
    builder = ExcelReportBuilder(config)
    builder.build(report, [], [], [], [], [])
    builder.save()

    wb = openpyxl.load_workbook(output)
    ws = wb["Dashboard Esecutivo"]
    cell_a1 = ws["A1"].value or ""
    assert "Sant'Uffizio" in cell_a1 or "Relais" in cell_a1
