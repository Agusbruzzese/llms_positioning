from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from src.export.styles import Colors, title_font
from src.models.response import NormalizedResponse


class CoverageHeatmapSheet:
    def build(
        self,
        ws: Worksheet,
        normalized: list[NormalizedResponse],
        query_texts: dict[str, str],  # query_id -> query_text
    ) -> None:
        ws.sheet_view.zoomScale = 85

        # Get unique queries and platforms
        queries = sorted(set(n.query_id for n in normalized))
        platforms = sorted(set(n.platform.value for n in normalized))

        # Build lookup: (query_id, platform) -> hotel_mentioned
        lookup = {(n.query_id, n.platform.value): n.hotel_mentioned for n in normalized}

        # Title row
        ws.merge_cells(f"A1:{get_column_letter(len(platforms)+2)}1")
        ws["A1"].value = "Mappa Copertura — Query × Piattaforma"
        ws["A1"].font = title_font()
        ws["A1"].alignment = Alignment(horizontal="center")
        ws["A1"].fill = PatternFill("solid", fgColor=Colors.CREAM)

        # Header row (platforms)
        ws.cell(row=2, column=1).value = "Query ID"
        ws.cell(row=2, column=2).value = "Testo Query"
        ws.column_dimensions["A"].width = 10
        ws.column_dimensions["B"].width = 45
        for col_idx, plat in enumerate(platforms, 3):
            cell = ws.cell(row=2, column=col_idx)
            cell.value = plat.replace("_", " ").title()
            cell.font = Font(bold=True, size=9, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor=Colors.DARK_BROWN)
            cell.alignment = Alignment(horizontal="center", wrap_text=True)
            ws.column_dimensions[get_column_letter(col_idx)].width = 12
        ws.row_dimensions[2].height = 35

        # Data rows
        found_fill = PatternFill("solid", fgColor="C6EFCE")    # green
        not_found_fill = PatternFill("solid", fgColor="FFC7CE")  # red
        center = Alignment(horizontal="center", vertical="center")

        for row_idx, qid in enumerate(queries, 3):
            ws.cell(row=row_idx, column=1).value = qid
            ws.cell(row=row_idx, column=2).value = query_texts.get(qid, qid)
            ws.cell(row=row_idx, column=2).font = Font(size=8)

            row_found = 0
            for col_idx, plat in enumerate(platforms, 3):
                found = lookup.get((qid, plat), False)
                cell = ws.cell(row=row_idx, column=col_idx)
                cell.value = "✓" if found else "✗"
                cell.fill = found_fill if found else not_found_fill
                cell.alignment = center
                cell.font = Font(bold=True, color="375623" if found else "9C0006")
                if found:
                    row_found += 1

            # Coverage % column
            total_plats = len(platforms)
            pct_cell = ws.cell(row=row_idx, column=len(platforms) + 3)
            pct_cell.value = f"{row_found}/{total_plats} ({row_found/total_plats:.0%})" if total_plats else "0/0"
            pct_cell.alignment = center
            pct_cell.font = Font(bold=True)

            ws.row_dimensions[row_idx].height = 18

        # Header for coverage column
        cov_header = ws.cell(row=2, column=len(platforms) + 3)
        cov_header.value = "Copertura"
        cov_header.font = Font(bold=True, size=9, color="FFFFFF")
        cov_header.fill = PatternFill("solid", fgColor=Colors.DARK_BROWN)
        cov_header.alignment = Alignment(horizontal="center")
        ws.column_dimensions[get_column_letter(len(platforms) + 3)].width = 14

        ws.auto_filter.ref = f"A2:{get_column_letter(len(platforms)+3)}2"
        ws.freeze_panes = "C3"
