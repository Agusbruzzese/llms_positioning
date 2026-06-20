import re
import unicodedata

from src.models.response import NormalizedResponse, PlatformName
from src.models.scoring import VisibilityScore


def _normalize(text: str) -> str:
    """Minúsculas, normaliza Unicode, reemplaza apóstrofes, elimina markdown."""
    text = text.lower()
    # Normaliza caracteres Unicode a NFC para consistencia
    text = unicodedata.normalize("NFC", text)
    # Ambos tipos de apóstrofe → ASCII
    text = text.replace("’", "'").replace("‘", "'")
    # Elimina markdown bold/italic
    text = re.sub(r"\*{1,2}|_{1,2}", "", text)
    return text


class VisibilityAnalyzer:
    """Determina si el hotel aparece en una respuesta y su prominencia."""

    NUMBERED_PATTERNS = [
        re.compile(r"^\s*\d+[.)]\s+(.+)$", re.MULTILINE),
        re.compile(r"^\s*\*\*\d+[.)]\*\*\s+(.+)$", re.MULTILINE),
        re.compile(r"^\s*#{1,3}\s+\d+[.)]\s+(.+)$", re.MULTILINE),
    ]
    BULLET_PATTERNS = [
        re.compile(r"^\s*[-•*]\s+(.+)$", re.MULTILINE),
    ]

    CORRECT_LOCATIONS = ["penango", "cioccaro", "monferrato"]
    WRONG_LOCATIONS = ["torino", "alba", "cuneo", "bra", "novara"]

    def __init__(self, hotel_config: dict) -> None:
        self._aliases: list[str] = [
            _normalize(a) for a in hotel_config.get("aliases", [])
        ]
        self._brand_terms: list[str] = [
            _normalize(k)
            for k in hotel_config.get("keywords", {}).get("primary", [])
        ]
        # Cargar pesos desde settings si disponibles
        self._weights = {"direct": 1.0, "alias": 0.8, "brand": 0.5}
        self._pos_scores = {1: 1.0, 2: 0.90, 3: 0.80, 4: 0.70, 5: 0.60}

    def analyze(self, response: NormalizedResponse, raw_text: str) -> VisibilityScore:
        norm_text = _normalize(raw_text)

        # Detectar tipo de mención
        mention_type = "none"
        for alias in self._aliases:
            if alias in norm_text:
                mention_type = "direct"
                break
        if mention_type == "none":
            for term in self._brand_terms:
                if term in norm_text:
                    mention_type = "brand"
                    break

        hotel_mentioned = mention_type != "none"
        position = self._extract_list_position(norm_text) if hotel_mentioned else None

        # Calcular score
        if not hotel_mentioned:
            base_score = 0.0
        else:
            weight = self._weights.get(mention_type, 0.5)
            if position is not None:
                pos_score = self._pos_scores.get(
                    position, max(0.1, 0.60 - (position - 5) * 0.05)
                )
            else:
                pos_score = 0.5  # mencionado pero no en lista estructurada
            base_score = round(weight * pos_score, 4)

        return VisibilityScore(
            query_id=response.query_id,
            platform=response.platform,
            score=min(base_score, 1.0),
            hotel_mentioned=hotel_mentioned,
            mention_type=mention_type,
            position_in_list=position,
            is_first_mentioned=(position == 1),
        )

    def _extract_list_position(self, norm_text: str) -> int | None:
        """Extrae posición 1-based en lista numerada o bullets."""
        lines = norm_text.splitlines()
        # Pass 1: numbered lists only
        position = 0
        for line in lines:
            for pat in self.NUMBERED_PATTERNS:
                m = pat.match(line)
                if m:
                    position += 1
                    if any(alias in m.group(1) for alias in self._aliases):
                        return position
                    break
        # Pass 2: bullets only (if no numbered list had the hotel)
        position = 0
        for line in lines:
            for pat in self.BULLET_PATTERNS:
                m = pat.match(line)
                if m:
                    position += 1
                    if any(alias in m.group(1) for alias in self._aliases):
                        return position
                    break
        return None

    def geographic_accuracy(self, raw_text: str, hotel_mentioned: bool) -> float | None:
        """Returns 1.0=correct, 0.0=wrong, 0.5=unknown, None=hotel not mentioned."""
        if not hotel_mentioned:
            return None
        norm = _normalize(raw_text)
        correct = sum(1 for h in self.CORRECT_LOCATIONS if h in norm)
        wrong = sum(1 for h in self.WRONG_LOCATIONS if h in norm)
        if correct == 0 and wrong == 0:
            return 0.5
        total = correct + wrong
        return round(correct / total, 2)

    def batch_analyze(
        self,
        responses: list[NormalizedResponse],
        raw_texts: dict[str, str],
    ) -> list[VisibilityScore]:
        return [
            self.analyze(r, raw_texts.get(r.raw_response_id, ""))
            for r in responses
        ]
