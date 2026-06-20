from openpyxl.styles import Font, PatternFill
from openpyxl.worksheet.worksheet import Worksheet

from src.export.styles import (
    Colors, center_align, left_align, score_fill, sentiment_fill,
    set_column_widths, style_data_row, style_header_row, thin_border,
)
from src.models.response import PlatformName, RawPlatformResponse
from src.models.scoring import OverallReport, SentimentScore, VisibilityScore


class PlatformDetailSheet:
    def build(
        self,
        ws: Worksheet,
        report: OverallReport,
        raw_responses: list[RawPlatformResponse],
        vis_scores: list[VisibilityScore],
        sent_scores: list[SentimentScore],
    ) -> None:
        ws.sheet_view.zoomScale = 85
        set_column_widths(ws, {"A": 12, "B": 40, "C": 14, "D": 14, "E": 14, "F": 14})

        current_row = 1
        for ps in report.platform_scores:
            current_row = self._add_platform_section(
                ws, ps.platform, raw_responses, vis_scores, sent_scores, current_row
            )
            current_row += 3  # espacio entre plataformas

    def _add_platform_section(
        self,
        ws: Worksheet,
        platform: PlatformName,
        all_raw: list[RawPlatformResponse],
        all_vis: list[VisibilityScore],
        all_sent: list[SentimentScore],
        start_row: int,
    ) -> int:
        # Encabezado de sección
        ws.merge_cells(f"A{start_row}:F{start_row}")
        header_cell = ws[f"A{start_row}"]
        header_cell.value = f"  {platform.value.upper()}"
        header_cell.font = Font(name="Calibri", bold=True, size=12, color=Colors.WHITE)
        header_cell.fill = PatternFill("solid", fgColor=Colors.DARK_GOLD)
        header_cell.alignment = left_align()
        ws.row_dimensions[start_row].height = 22

        # Tabla de queries
        row = start_row + 1
        headers = ["Query ID", "Testo Query", "Hotel Trovato", "Score", "Sentimento", "Latenza (ms)"]
        style_header_row(ws, row, len(headers))
        for col, h in enumerate(headers, 1):
            ws.cell(row=row, column=col).value = h
        row += 1

        p_raw = [r for r in all_raw if r.platform == platform]
        vis_map = {vs.query_id: vs for vs in all_vis if vs.platform == platform}
        sent_map = {ss.query_id: ss for ss in all_sent if ss.platform == platform}

        for i, raw in enumerate(p_raw):
            vs = vis_map.get(raw.query_id)
            ss = sent_map.get(raw.query_id)
            style_data_row(ws, row, len(headers), alternate=(i % 2 == 0))

            ws.cell(row=row, column=1).value = raw.query_id
            ws.cell(row=row, column=2).value = raw.query_text[:80]

            found_cell = ws.cell(row=row, column=3)
            found_cell.value = "Sì" if (vs and vs.hotel_mentioned) else "No"
            found_cell.fill = PatternFill("solid", fgColor=Colors.SCORE_HIGH if (vs and vs.hotel_mentioned) else Colors.SCORE_LOW)
            found_cell.alignment = center_align()

            if vs:
                score_cell = ws.cell(row=row, column=4)
                score_cell.value = round(vs.score, 3)
                score_cell.fill = score_fill(vs.score)
                score_cell.alignment = center_align()

            if ss:
                sent_cell = ws.cell(row=row, column=5)
                sent_cell.value = ss.label.value
                sent_cell.fill = sentiment_fill(ss.label)
                sent_cell.alignment = center_align()

            ws.cell(row=row, column=6).value = raw.latency_ms
            row += 1

        return row
