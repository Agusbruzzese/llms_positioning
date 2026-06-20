from openpyxl.styles import Font, PatternFill
from openpyxl.worksheet.worksheet import Worksheet

from src.export.styles import (
    Colors, center_align, left_align, set_column_widths,
    style_data_row, style_header_row, thin_border,
)
from src.models.report import CompetitorAnalysis
from src.models.scoring import OverallReport


class CompetitorMappingSheet:
    def build(
        self,
        ws: Worksheet,
        competitor_analyses: list[CompetitorAnalysis],
        report: OverallReport,
    ) -> None:
        ws.sheet_view.zoomScale = 85
        set_column_widths(ws, {"A": 28, "B": 16, "C": 18, "D": 22, "E": 14, "F": 14})

        # Título
        ws.merge_cells("A1:F1")
        ws["A1"].value = "Analisi della Concorrenza — Piemonte"
        ws["A1"].font = Font(name="Calibri", bold=True, size=13, color=Colors.DARK_BROWN)
        ws["A1"].alignment = center_align()

        self._add_threat_table(ws, competitor_analyses, start_row=3)
        self._add_platform_matrix(ws, competitor_analyses, report, start_row=len(competitor_analyses) + 7)

    def _add_threat_table(
        self, ws: Worksheet, analyses: list[CompetitorAnalysis], start_row: int
    ) -> None:
        headers = ["Concorrente", "Menzioni Totali", "Co-menzionato", "Al posto dell'Hotel", "Pos. Media", "Minaccia"]
        style_header_row(ws, start_row, len(headers))
        for col, h in enumerate(headers, 1):
            ws.cell(row=start_row, column=col).value = h

        threat_colors = {"high": Colors.SCORE_LOW, "medium": Colors.SCORE_MEDIUM, "low": Colors.SCORE_HIGH}
        for i, ca in enumerate(analyses):
            row = start_row + 1 + i
            style_data_row(ws, row, len(headers), alternate=(i % 2 == 0))
            ws.cell(row=row, column=1).value = ca.competitor_name
            ws.cell(row=row, column=2).value = ca.mention_count_total
            ws.cell(row=row, column=3).value = ca.co_mentioned_with_hotel
            ws.cell(row=row, column=4).value = ca.mentioned_instead_of_hotel
            ws.cell(row=row, column=5).value = (
                f"{ca.avg_position:.1f}" if ca.avg_position else "N/A"
            )
            threat_cell = ws.cell(row=row, column=6)
            threat_cell.value = ca.threat_level.upper()
            threat_cell.fill = PatternFill("solid", fgColor=threat_colors.get(ca.threat_level, Colors.WHITE))
            threat_cell.font = Font(name="Calibri", bold=True, size=10, color=Colors.WHITE)
            threat_cell.alignment = center_align()

    def _add_platform_matrix(
        self,
        ws: Worksheet,
        analyses: list[CompetitorAnalysis],
        report: OverallReport,
        start_row: int,
    ) -> None:
        ws.merge_cells(f"A{start_row}:F{start_row}")
        ws[f"A{start_row}"].value = "Menzioni per Piattaforma"
        ws[f"A{start_row}"].font = Font(name="Calibri", bold=True, size=11)

        platforms = [ps.platform.value for ps in report.platform_scores]
        header_row = start_row + 1
        ws.cell(row=header_row, column=1).value = "Competidor"
        for j, plat in enumerate(platforms, 2):
            ws.cell(row=header_row, column=j).value = plat.capitalize()

        style_header_row(ws, header_row, len(platforms) + 1)

        max_count = max(
            (max(ca.mention_count_per_platform.values(), default=0) for ca in analyses),
            default=1
        )

        for i, ca in enumerate(analyses):
            row = header_row + 1 + i
            ws.cell(row=row, column=1).value = ca.competitor_name
            for j, plat in enumerate(platforms, 2):
                count = ca.mention_count_per_platform.get(plat, 0)
                cell = ws.cell(row=row, column=j)
                cell.value = count
                cell.alignment = center_align()
                # Heatmap: más menciones → más rojo
                intensity = int(255 - (count / max(max_count, 1)) * 180)
                hex_color = f"FF{intensity:02X}{intensity:02X}"
                cell.fill = PatternFill("solid", fgColor=hex_color)
