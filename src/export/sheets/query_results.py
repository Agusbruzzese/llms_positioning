from openpyxl.styles import PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from src.export.styles import (
    Colors, center_align, score_fill, sentiment_fill,
    set_column_widths, style_data_row, style_header_row, thin_border,
)
from src.models.response import NormalizedResponse, RawPlatformResponse
from src.models.scoring import SentimentScore, VisibilityScore


class QueryResultsDetailSheet:
    def build(
        self,
        ws: Worksheet,
        normalized: list[NormalizedResponse],
        vis_scores: list[VisibilityScore],
        sent_scores: list[SentimentScore],
        raw_responses: list[RawPlatformResponse],
    ) -> None:
        ws.sheet_view.zoomScale = 85
        set_column_widths(ws, {
            "A": 10, "B": 12, "C": 40, "D": 12, "E": 14,
            "F": 10, "G": 14, "H": 12, "I": 30, "J": 50,
        })

        headers = [
            "Query ID", "Categoria", "Testo Query", "Piattaforma",
            "Hotel Trovato", "Posizione", "Sentimento", "Score",
            "Concorrenti", "Estratto Risposta",
        ]
        style_header_row(ws, 1, len(headers))
        for col, h in enumerate(headers, 1):
            ws.cell(row=1, column=col).value = h

        # Índices para lookup rápido
        vis_map = {(vs.query_id, vs.platform.value): vs for vs in vis_scores}
        sent_map = {(ss.query_id, ss.platform.value): ss for ss in sent_scores}
        raw_map = {r.id: r for r in raw_responses}

        for i, norm in enumerate(normalized):
            row = i + 2
            vs = vis_map.get((norm.query_id, norm.platform.value))
            ss = sent_map.get((norm.query_id, norm.platform.value))
            raw = raw_map.get(norm.raw_response_id)

            style_data_row(ws, row, len(headers), alternate=(i % 2 == 0))

            ws.cell(row=row, column=1).value = norm.query_id
            ws.cell(row=row, column=2).value = norm.query_category.value
            ws.cell(row=row, column=3).value = raw.query_text if raw else ""
            ws.cell(row=row, column=4).value = norm.platform.value

            found_cell = ws.cell(row=row, column=5)
            found_cell.value = "Sì" if norm.hotel_mentioned else "No"
            found_cell.fill = PatternFill("solid", fgColor=Colors.SCORE_HIGH if norm.hotel_mentioned else Colors.SCORE_LOW)
            found_cell.alignment = center_align()

            ws.cell(row=row, column=6).value = (
                vs.position_in_list if vs and vs.position_in_list else "—"
            )

            if ss:
                sent_cell = ws.cell(row=row, column=7)
                sent_cell.value = ss.label.value
                sent_cell.fill = sentiment_fill(ss.label)
                sent_cell.alignment = center_align()

            if vs:
                score_cell = ws.cell(row=row, column=8)
                score_cell.value = round(vs.score, 3)
                score_cell.fill = score_fill(vs.score)
                score_cell.alignment = center_align()

            ws.cell(row=row, column=9).value = ", ".join(norm.competitor_mentions[:3])
            ws.cell(row=row, column=10).value = (
                raw.response_text[:200] + "..." if raw and len(raw.response_text) > 200
                else (raw.response_text if raw else "")
            )

        # AutoFilter
        ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}1"
        ws.freeze_panes = "A2"
