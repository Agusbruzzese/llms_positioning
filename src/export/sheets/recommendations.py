from openpyxl.styles import Font, PatternFill
from openpyxl.worksheet.worksheet import Worksheet

from src.export.styles import (
    Colors, center_align, left_align, set_column_widths, thin_border,
)
from src.models.scoring import OverallReport


PRIORITY_MAP = {
    "CRITICO": ("1 - Immediato", Colors.PRIORITY_HIGH, "⚠"),
    "URGENTE": ("1 - Immediato", Colors.PRIORITY_HIGH, "⚠"),
    "IMPORTANTE": ("2 - 30 giorni", Colors.PRIORITY_MEDIUM, "→"),
    "CONCORRENZA": ("2 - 30 giorni", Colors.PRIORITY_MEDIUM, "→"),
    "MIGLIORAMENTO": ("3 - 90 giorni", Colors.PRIORITY_LOW, "↑"),
}


class RecommendationsSheet:
    def build(self, ws: Worksheet, report: OverallReport) -> None:
        ws.sheet_view.zoomScale = 85
        set_column_widths(ws, {"A": 6, "B": 16, "C": 20, "D": 65, "E": 22})

        # Título
        ws.merge_cells("A1:E1")
        ws["A1"].value = f"Piano d'Azione — {report.hotel_name}"
        ws["A1"].font = Font(name="Calibri", bold=True, size=14, color=Colors.DARK_BROWN)
        ws["A1"].fill = PatternFill("solid", fgColor=Colors.CREAM)
        ws["A1"].alignment = center_align()
        ws.row_dimensions[1].height = 28

        ws.merge_cells("A2:E2")
        ws["A2"].value = f"Generato: {report.report_date}  |  Visibilità globale: {report.global_visibility_rate:.1%}  |  Sentimento: {report.global_sentiment.value}"
        ws["A2"].font = Font(name="Calibri", size=9, italic=True, color="666666")
        ws["A2"].alignment = center_align()

        # Cabecera tabla
        row = 4
        headers = ["#", "Scadenza", "Categoria", "Raccomandazione", "Priorità"]
        for col, h in enumerate(headers, 1):
            cell = ws.cell(row=row, column=col)
            cell.value = h
            cell.font = Font(name="Calibri", bold=True, size=10, color=Colors.WHITE)
            cell.fill = PatternFill("solid", fgColor=Colors.DARK_GOLD)
            cell.alignment = center_align()
            cell.border = thin_border()

        row = 5
        for i, rec in enumerate(report.recommendations):
            # Detectar prioridad desde el prefijo [TIPO]
            priority_key = "MEJORA"
            for key in PRIORITY_MAP:
                if key in rec:
                    priority_key = key
                    break
            plazo, bg_color, icon = PRIORITY_MAP[priority_key]

            ws.row_dimensions[row].height = 40
            fill = PatternFill("solid", fgColor=bg_color)

            num_cell = ws.cell(row=row, column=1)
            num_cell.value = i + 1
            num_cell.font = Font(name="Calibri", bold=True, size=10)
            num_cell.alignment = center_align()
            num_cell.fill = fill
            num_cell.border = thin_border()

            plazo_cell = ws.cell(row=row, column=2)
            plazo_cell.value = plazo
            plazo_cell.font = Font(name="Calibri", size=10)
            plazo_cell.alignment = center_align()
            plazo_cell.fill = fill
            plazo_cell.border = thin_border()

            # Categoría: extraer del bracket [TIPO]
            import re
            cat_match = re.match(r"\[([^\]]+)\]", rec)
            cat = cat_match.group(1) if cat_match else "GENERAL"
            cat_cell = ws.cell(row=row, column=3)
            cat_cell.value = cat
            cat_cell.font = Font(name="Calibri", bold=True, size=10)
            cat_cell.alignment = center_align()
            cat_cell.fill = fill
            cat_cell.border = thin_border()

            # Texto limpio (sin el prefijo)
            clean_text = re.sub(r"^\[[^\]]+\]\s*", "", rec)
            text_cell = ws.cell(row=row, column=4)
            text_cell.value = clean_text
            text_cell.font = Font(name="Calibri", size=10)
            text_cell.alignment = left_align()
            text_cell.fill = fill
            text_cell.border = thin_border()

            icon_cell = ws.cell(row=row, column=5)
            icon_cell.value = f"{icon} {priority_key}"
            icon_cell.font = Font(name="Calibri", bold=True, size=10)
            icon_cell.alignment = center_align()
            icon_cell.fill = fill
            icon_cell.border = thin_border()

            row += 1
