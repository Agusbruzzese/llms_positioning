from collections import Counter

from openpyxl.chart import BarChart, Reference
from openpyxl.styles import Font, PatternFill
from openpyxl.worksheet.worksheet import Worksheet

from src.export.styles import (
    Colors, center_align, set_column_widths, style_data_row, style_header_row,
)
from src.models.response import NormalizedResponse, RawPlatformResponse


class AreaVisibilitySheet:
    def build(
        self,
        ws: Worksheet,
        normalized: list[NormalizedResponse],
        raw_responses: list[RawPlatformResponse],
    ) -> None:
        ws.sheet_view.zoomScale = 85
        set_column_widths(ws, {"A": 22, "B": 14, "C": 14, "D": 14, "E": 14, "F": 14, "G": 14})

        ws.merge_cells("A1:G1")
        ws["A1"].value = "Visibilità dell'Area — Piemonte / Monferrato / Langhe"
        ws["A1"].font = Font(name="Calibri", bold=True, size=13, color=Colors.DARK_BROWN)
        ws["A1"].alignment = center_align()

        # Frecuencia total de keywords
        keyword_counter: Counter = Counter()
        for norm in normalized:
            for kw in norm.area_keywords_found:
                keyword_counter[kw] += 1

        # Tabla de frecuencias
        row = 3
        headers = ["Keyword Area", "Menzioni Totali", "% Query"]
        style_header_row(ws, row, len(headers))
        for col, h in enumerate(headers, 1):
            ws.cell(row=row, column=col).value = h

        total_responses = len(normalized)
        sorted_kws = keyword_counter.most_common()
        for i, (kw, count) in enumerate(sorted_kws):
            r = row + 1 + i
            style_data_row(ws, r, len(headers), alternate=(i % 2 == 0))
            ws.cell(row=r, column=1).value = kw
            ws.cell(row=r, column=2).value = count
            pct_cell = ws.cell(row=r, column=3)
            pct_cell.value = f"{count/max(total_responses,1):.1%}"
            intensity = min(count * 15, 200)
            pct_cell.fill = PatternFill("solid", fgColor=f"27{255-intensity:02X}60")

        if sorted_kws:
            chart_start = row + len(sorted_kws) + 3
            self._add_keyword_chart(ws, sorted_kws[:10], row, chart_start)

    def _add_keyword_chart(
        self, ws: Worksheet, kw_data: list, data_start_row: int, chart_row: int
    ) -> None:
        chart = BarChart()
        chart.type = "bar"
        chart.title = "Frequenza delle Keyword di Area"
        chart.y_axis.title = "Menzioni"
        chart.style = 10
        chart.width = 20
        chart.height = 12

        data = Reference(
            ws,
            min_col=2,
            min_row=data_start_row,
            max_row=data_start_row + len(kw_data),
        )
        cats = Reference(
            ws,
            min_col=1,
            min_row=data_start_row + 1,
            max_row=data_start_row + len(kw_data),
        )
        chart.add_data(data, titles_from_data=True)
        chart.set_categories(cats)
        ws.add_chart(chart, f"A{chart_row}")
