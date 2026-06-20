from datetime import datetime
from pathlib import Path

import openpyxl

from src.export.sheets.area_visibility import AreaVisibilitySheet
from src.export.sheets.competitor_map import CompetitorMappingSheet
from src.export.sheets.coverage_heatmap import CoverageHeatmapSheet
from src.export.sheets.executive import ExecutiveDashboardSheet
from src.export.sheets.platform_detail import PlatformDetailSheet
from src.export.sheets.query_results import QueryResultsDetailSheet
from src.export.sheets.recommendations import RecommendationsSheet
from src.export.sheets.sentiment_sheet import SentimentAnalysisSheet
from src.models.report import CompetitorAnalysis, ExcelReportConfig
from src.models.response import NormalizedResponse, RawPlatformResponse
from src.models.scoring import OverallReport, SentimentScore, VisibilityScore


class ExcelReportBuilder:
    SHEET_NAMES = [
        "Dashboard Esecutivo",
        "Dettaglio Piattaforme",
        "Risultati Query",
        "Mappa Copertura",
        "Mappa Concorrenti",
        "Visibilità Area",
        "Analisi Sentimento",
        "Raccomandazioni",
    ]

    def __init__(self, config: ExcelReportConfig) -> None:
        self._config = config
        self._wb = openpyxl.Workbook()

    def build(
        self,
        report: OverallReport,
        raw_responses: list[RawPlatformResponse],
        normalized: list[NormalizedResponse],
        vis_scores: list[VisibilityScore],
        sent_scores: list[SentimentScore],
        competitor_analyses: list[CompetitorAnalysis],
    ) -> None:
        # Eliminar hoja por defecto
        self._wb.remove(self._wb.active)

        ws1 = self._wb.create_sheet("Dashboard Esecutivo")
        ExecutiveDashboardSheet().build(ws1, report)

        ws2 = self._wb.create_sheet("Dettaglio Piattaforme")
        PlatformDetailSheet().build(ws2, report, raw_responses, vis_scores, sent_scores)

        ws3 = self._wb.create_sheet("Risultati Query")
        QueryResultsDetailSheet().build(ws3, normalized, vis_scores, sent_scores, raw_responses)

        query_texts = {r.query_id: r.query_text for r in raw_responses}
        ws_heatmap = self._wb.create_sheet("Mappa Copertura")
        CoverageHeatmapSheet().build(ws_heatmap, normalized, query_texts)

        ws4 = self._wb.create_sheet("Mappa Concorrenti")
        CompetitorMappingSheet().build(ws4, competitor_analyses, report)

        ws5 = self._wb.create_sheet("Visibilità Area")
        AreaVisibilitySheet().build(ws5, normalized, raw_responses)

        ws6 = self._wb.create_sheet("Analisi Sentimento")
        SentimentAnalysisSheet().build(ws6, sent_scores, report)

        ws7 = self._wb.create_sheet("Raccomandazioni")
        RecommendationsSheet().build(ws7, report)

        self._wb.active = self._wb["Dashboard Esecutivo"]
        self._set_workbook_properties(report)

    def save(self, output_path: str | None = None) -> str:
        if output_path is None:
            output_path = self._config.output_path
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        self._wb.save(output_path)
        return str(Path(output_path).resolve())

    def _set_workbook_properties(self, report: OverallReport) -> None:
        props = self._wb.properties
        props.title = "Hotel AI Positioning Report"
        props.creator = "A.Roma Lifestyle Hotel — AI Assessment Tool"
        props.description = f"{report.hotel_name} — {report.report_date}"
        props.keywords = "hotel, roma, AI positioning, lifestyle, vaticano, villa pamphili"
