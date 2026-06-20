from openpyxl.chart import BarChart, Reference
from openpyxl.styles import Font
from openpyxl.worksheet.worksheet import Worksheet

from src.export.styles import (
    Colors, center_align, left_align, sentiment_fill,
    set_column_widths, style_data_row, style_header_row,
)
from src.models.scoring import OverallReport, SentimentLabel, SentimentScore


class SentimentAnalysisSheet:
    def build(
        self,
        ws: Worksheet,
        sentiment_scores: list[SentimentScore],
        report: OverallReport,
    ) -> None:
        ws.sheet_view.zoomScale = 85
        set_column_widths(ws, {"A": 18, "B": 14, "C": 14, "D": 14, "E": 16, "F": 16, "G": 18})

        ws.merge_cells("A1:G1")
        ws["A1"].value = "Analisi del Sentimento per Piattaforma"
        ws["A1"].font = Font(name="Calibri", bold=True, size=13, color=Colors.DARK_BROWN)
        ws["A1"].alignment = center_align()

        # Tabla resumen
        row = 3
        headers = ["Piattaforma", "Positivo %", "Neutro %", "Negativo %", "Non Menzionato %", "Polarità Media", "Soggettività Media"]
        style_header_row(ws, row, len(headers))
        for col, h in enumerate(headers, 1):
            ws.cell(row=row, column=col).value = h

        platforms = sorted(set(ss.platform for ss in sentiment_scores), key=lambda p: p.value)
        for i, platform in enumerate(platforms):
            p_scores = [ss for ss in sentiment_scores if ss.platform == platform]
            counts = {label: 0 for label in SentimentLabel}
            for ss in p_scores:
                counts[ss.label] += 1
            total = len(p_scores)

            r = row + 1 + i
            style_data_row(ws, r, len(headers), alternate=(i % 2 == 0))
            ws.cell(row=r, column=1).value = platform.value.capitalize()

            for col_idx, label in enumerate([
                SentimentLabel.POSITIVE, SentimentLabel.NEUTRAL,
                SentimentLabel.NEGATIVE, SentimentLabel.NOT_MENTIONED
            ], 2):
                cell = ws.cell(row=r, column=col_idx)
                cell.value = f"{counts[label]/max(total,1):.1%}"
                cell.fill = sentiment_fill(label)
                cell.alignment = center_align()

            real = [ss for ss in p_scores if ss.label != SentimentLabel.NOT_MENTIONED]
            avg_pol = sum(ss.polarity for ss in real) / len(real) if real else 0.0
            avg_sub = sum(ss.subjectivity for ss in real) / len(real) if real else 0.0
            ws.cell(row=r, column=6).value = round(avg_pol, 3)
            ws.cell(row=r, column=7).value = round(avg_sub, 3)

        # Frases representativas
        rep_row = row + len(platforms) + 4
        self._add_representative_sentences(ws, sentiment_scores, rep_row)

    def _add_representative_sentences(
        self, ws: Worksheet, scores: list[SentimentScore], start_row: int
    ) -> None:
        ws.merge_cells(f"A{start_row}:G{start_row}")
        ws[f"A{start_row}"].value = "Frasi Rappresentative sull'Hotel"
        ws[f"A{start_row}"].font = Font(name="Calibri", bold=True, size=11)

        pos = [ss for ss in scores if ss.label == SentimentLabel.POSITIVE and ss.relevant_sentences]
        neg = [ss for ss in scores if ss.label == SentimentLabel.NEGATIVE and ss.relevant_sentences]

        row = start_row + 2
        for label_text, items, color in [
            ("POSITIVE (Top 5)", pos[:5], Colors.SENTIMENT_POSITIVE),
            ("NEGATIVE (Top 5)", neg[:5], Colors.SENTIMENT_NEGATIVE),
        ]:
            ws.merge_cells(f"A{row}:G{row}")
            ws[f"A{row}"].value = label_text
            ws[f"A{row}"].font = Font(name="Calibri", bold=True, size=10)
            row += 1
            for item in items:
                if item.relevant_sentences:
                    ws.merge_cells(f"A{row}:G{row}")
                    cell = ws[f"A{row}"]
                    cell.value = f"[{item.platform.value}] {item.relevant_sentences[0][:200]}"
                    cell.font = Font(name="Calibri", italic=True, size=9)
                    from openpyxl.styles import PatternFill
                    cell.fill = PatternFill("solid", fgColor=color)
                    cell.alignment = left_align()
                    row += 1
            row += 1
