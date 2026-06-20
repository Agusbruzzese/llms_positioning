from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from src.models.scoring import SentimentLabel


class Colors:
    # Paleta corporativa LDC Hotels
    DARK_GOLD = "B8860B"
    LIGHT_GOLD = "DAA520"
    CREAM = "FFF8DC"
    DARK_BROWN = "3E1C00"
    HEADER_BG = "2C3E50"
    ALTERNATE_ROW = "F2F2F2"
    WHITE = "FFFFFF"
    LIGHT_BLUE = "EBF5FB"

    # Semáforo de puntuación
    SCORE_HIGH = "27AE60"
    SCORE_MEDIUM = "F39C12"
    SCORE_LOW = "E74C3C"

    # Sentimiento
    SENTIMENT_POSITIVE = "D5F5E3"
    SENTIMENT_NEUTRAL = "F2F3F4"
    SENTIMENT_NEGATIVE = "FADBD8"

    # Prioridad en recomendaciones
    PRIORITY_HIGH = "FADBD8"
    PRIORITY_MEDIUM = "FDEBD0"
    PRIORITY_LOW = "FEFDE7"


def header_font() -> Font:
    return Font(name="Calibri", bold=True, color=Colors.WHITE, size=11)


def title_font() -> Font:
    return Font(name="Calibri", bold=True, color=Colors.DARK_BROWN, size=14)


def body_font() -> Font:
    return Font(name="Calibri", size=10)


def header_fill() -> PatternFill:
    return PatternFill("solid", fgColor=Colors.HEADER_BG)


def gold_fill() -> PatternFill:
    return PatternFill("solid", fgColor=Colors.DARK_GOLD)


def alternate_fill() -> PatternFill:
    return PatternFill("solid", fgColor=Colors.ALTERNATE_ROW)


def score_fill(score: float) -> PatternFill:
    if score >= 0.7:
        color = Colors.SCORE_HIGH
    elif score >= 0.3:
        color = Colors.SCORE_MEDIUM
    else:
        color = Colors.SCORE_LOW
    return PatternFill("solid", fgColor=color)


def sentiment_fill(label: SentimentLabel) -> PatternFill:
    color_map = {
        SentimentLabel.POSITIVE: Colors.SENTIMENT_POSITIVE,
        SentimentLabel.NEUTRAL: Colors.SENTIMENT_NEUTRAL,
        SentimentLabel.NEGATIVE: Colors.SENTIMENT_NEGATIVE,
        SentimentLabel.NOT_MENTIONED: Colors.ALTERNATE_ROW,
    }
    return PatternFill("solid", fgColor=color_map.get(label, Colors.WHITE))


def thin_border() -> Border:
    side = Side(style="thin", color="CCCCCC")
    return Border(left=side, right=side, top=side, bottom=side)


def center_align() -> Alignment:
    return Alignment(horizontal="center", vertical="center", wrap_text=True)


def left_align() -> Alignment:
    return Alignment(horizontal="left", vertical="center", wrap_text=True)


def set_column_widths(ws, widths: dict) -> None:
    for col_letter, width in widths.items():
        ws.column_dimensions[col_letter].width = width


def style_header_row(ws, row: int, n_cols: int) -> None:
    for col in range(1, n_cols + 1):
        cell = ws.cell(row=row, column=col)
        cell.font = header_font()
        cell.fill = header_fill()
        cell.alignment = center_align()
        cell.border = thin_border()


def style_data_row(ws, row: int, n_cols: int, alternate: bool = False) -> None:
    fill = alternate_fill() if alternate else PatternFill("solid", fgColor=Colors.WHITE)
    for col in range(1, n_cols + 1):
        cell = ws.cell(row=row, column=col)
        cell.font = body_font()
        cell.fill = fill
        cell.alignment = left_align()
        cell.border = thin_border()
