from openpyxl.chart import BarChart, PieChart, Reference
from openpyxl.styles import Font, PatternFill
from openpyxl.worksheet.worksheet import Worksheet

from src.export.styles import (
    Colors, center_align, gold_fill, left_align, score_fill,
    set_column_widths, style_data_row, style_header_row, thin_border, title_font,
)
from src.models.scoring import OverallReport, SentimentLabel


class ExecutiveDashboardSheet:
    def build(self, ws: Worksheet, report: OverallReport) -> None:
        ws.sheet_view.zoomScale = 85
        set_column_widths(ws, {"A": 22, "B": 16, "C": 16, "D": 16, "E": 16, "F": 20, "G": 18})

        # Título
        ws.merge_cells("A1:G1")
        title_cell = ws["A1"]
        title_cell.value = f"AI Positioning Report — {report.hotel_name}"
        title_cell.font = Font(name="Calibri", bold=True, size=16, color=Colors.DARK_BROWN)
        title_cell.fill = PatternFill("solid", fgColor=Colors.CREAM)
        title_cell.alignment = center_align()

        ws.merge_cells("A2:G2")
        sub = ws["A2"]
        sub.value = f"Data analisi: {report.report_date}  |  Piattaforme: {report.total_platforms}  |  Query eseguite: {report.total_queries}"
        sub.font = Font(name="Calibri", size=10, italic=True, color="666666")
        sub.alignment = center_align()

        ws.row_dimensions[1].height = 30
        ws.row_dimensions[2].height = 20

        # KPI Cards (fila 4-7)
        self._add_kpi_cards(ws, report, start_row=4)

        # Tabla comparativa plataformas (fila 9+)
        self._add_platform_table(ws, report, start_row=9)

        # Gráficos
        chart_start = 9 + len(report.platform_scores) + 4
        self._add_visibility_bar_chart(ws, report, chart_start)

    def _add_kpi_cards(self, ws: Worksheet, report: OverallReport, start_row: int) -> None:
        kpis = [
            ("Visibilità Globale", f"{report.global_visibility_rate:.1%}", Colors.SCORE_HIGH if report.global_visibility_rate >= 0.5 else Colors.SCORE_MEDIUM),
            ("Sentimento Globale", report.global_sentiment.value.upper(), Colors.SENTIMENT_POSITIVE if report.global_sentiment == SentimentLabel.POSITIVE else Colors.SENTIMENT_NEGATIVE),
            ("Migliore Piattaforma", report.best_performing_platform.upper(), Colors.LIGHT_GOLD),
            ("Peggiore Piattaforma", report.worst_performing_platform.upper(), Colors.SCORE_LOW),
        ]
        ws.row_dimensions[start_row].height = 14
        ws.row_dimensions[start_row + 1].height = 28
        ws.row_dimensions[start_row + 2].height = 22

        cols = ["A", "B", "C", "D"]
        for i, (label, value, color) in enumerate(kpis):
            col = cols[i % 4]
            next_col = cols[(i % 4) + 1] if (i % 4) < 3 else "E"
            label_cell = ws[f"{col}{start_row + 1}"]
            label_cell.value = label
            label_cell.font = Font(name="Calibri", bold=True, size=9, color="666666")
            label_cell.alignment = center_align()

            val_cell = ws[f"{col}{start_row + 2}"]
            val_cell.value = value
            val_cell.font = Font(name="Calibri", bold=True, size=14, color=Colors.DARK_BROWN)
            val_cell.fill = PatternFill("solid", fgColor=color)
            val_cell.alignment = center_align()
            val_cell.border = thin_border()

    def _add_platform_table(self, ws: Worksheet, report: OverallReport, start_row: int) -> None:
        headers = ["Piattaforma", "Query", "Visibilità %", "Score Medio", "Sentimento", "Pos. Media", "Stato"]
        style_header_row(ws, start_row, len(headers))
        for col, h in enumerate(headers, 1):
            ws.cell(row=start_row, column=col).value = h

        for i, ps in enumerate(report.platform_scores):
            row = start_row + 1 + i
            style_data_row(ws, row, len(headers), alternate=(i % 2 == 0))
            ws.cell(row=row, column=1).value = ps.platform.value.capitalize()
            ws.cell(row=row, column=2).value = ps.total_queries
            vis_cell = ws.cell(row=row, column=3)
            vis_cell.value = f"{ps.visibility_rate:.1%}"
            vis_cell.fill = score_fill(ps.visibility_rate)
            score_cell = ws.cell(row=row, column=4)
            score_cell.value = round(ps.avg_visibility_score, 3)
            score_cell.fill = score_fill(ps.avg_visibility_score)
            ws.cell(row=row, column=5).value = ps.dominant_sentiment.value
            ws.cell(row=row, column=6).value = (
                f"{ps.avg_position_in_list:.1f}" if ps.avg_position_in_list else "N/A"
            )
            ws.cell(row=row, column=7).value = (
                "✓ OK" if ps.successful_queries == ps.total_queries else
                f"⚠ {ps.successful_queries}/{ps.total_queries}"
            )

    def _add_visibility_bar_chart(
        self, ws: Worksheet, report: OverallReport, start_row: int
    ) -> None:
        # Tabla auxiliar para el gráfico
        data_row = start_row
        ws.cell(row=data_row, column=1).value = "Piattaforma"
        ws.cell(row=data_row, column=2).value = "Visibilità %"
        for i, ps in enumerate(report.platform_scores):
            ws.cell(row=data_row + 1 + i, column=1).value = ps.platform.value
            ws.cell(row=data_row + 1 + i, column=2).value = round(ps.visibility_rate, 4)

        chart = BarChart()
        chart.type = "col"
        chart.title = "Visibilità per Piattaforma"
        chart.y_axis.title = "Tasso di Visibilità"
        chart.x_axis.title = "Piattaforma"
        chart.style = 10
        chart.width = 20
        chart.height = 12

        data = Reference(
            ws,
            min_col=2,
            min_row=data_row,
            max_row=data_row + len(report.platform_scores),
        )
        cats = Reference(
            ws,
            min_col=1,
            min_row=data_row + 1,
            max_row=data_row + len(report.platform_scores),
        )
        chart.add_data(data, titles_from_data=True)
        chart.set_categories(cats)
        ws.add_chart(chart, f"A{start_row + len(report.platform_scores) + 3}")
