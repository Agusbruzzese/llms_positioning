import re

from textblob import TextBlob

from src.models.response import NormalizedResponse, PlatformName
from src.models.scoring import SentimentLabel, SentimentScore

# Adjetivos hoteleros italianos → ajuste de polaridad
ITALIAN_HOTEL_TERMS: dict[str, float] = {
    # positivos
    "eccellente": 0.25, "lusso": 0.15, "lussuoso": 0.20, "elegante": 0.15,
    "raffinato": 0.20, "imperdibile": 0.25, "magnifico": 0.25, "incantevole": 0.25,
    "meraviglioso": 0.25, "splendido": 0.20, "accogliente": 0.15, "romantico": 0.15,
    "esclusivo": 0.20, "panoramico": 0.10, "tipico": 0.10, "autentico": 0.15,
    "stellato": 0.20, "benessere": 0.15, "relax": 0.10, "spa": 0.10,
    "charme": 0.15, "boutique": 0.10, "storico": 0.10, "affascinante": 0.20,
    "consigliatissimo": 0.30, "consigliato": 0.20, "ottimo": 0.20,
    # negativos
    "deludente": -0.25, "mediocre": -0.20, "caro": -0.05, "costoso": -0.05,
    "rumoroso": -0.15, "sporco": -0.30, "trascurato": -0.20, "scadente": -0.25,
}


def _split_sentences(text: str) -> list[str]:
    return re.split(r"(?<=[.!?])\s+", text.strip())


class SentimentAnalyzer:
    def __init__(self, model: str = "textblob") -> None:
        self._model = model

    def analyze(
        self,
        response: NormalizedResponse,
        raw_text: str,
        hotel_aliases: list[str],
    ) -> SentimentScore:
        if not response.hotel_mentioned or not raw_text.strip():
            return SentimentScore(
                query_id=response.query_id,
                platform=response.platform,
                label=SentimentLabel.NOT_MENTIONED,
                polarity=0.0,
                subjectivity=0.0,
                confidence=1.0,
                relevant_sentences=[],
            )

        sentences = self._extract_context_sentences(raw_text, hotel_aliases)
        if not sentences:
            sentences = [raw_text[:500]]

        polarities = []
        subjectivities = []
        for sent in sentences:
            blob = TextBlob(sent)
            pol = blob.sentiment.polarity
            sub = blob.sentiment.subjectivity
            # Ajuste italiano
            pol += self._italian_boost(sent)
            pol = max(-1.0, min(1.0, pol))
            polarities.append(pol)
            subjectivities.append(sub)

        avg_pol = sum(polarities) / len(polarities)
        avg_sub = sum(subjectivities) / len(subjectivities)

        if avg_pol > 0.1:
            label = SentimentLabel.POSITIVE
        elif avg_pol < -0.1:
            label = SentimentLabel.NEGATIVE
        else:
            label = SentimentLabel.NEUTRAL

        return SentimentScore(
            query_id=response.query_id,
            platform=response.platform,
            label=label,
            polarity=round(avg_pol, 4),
            subjectivity=round(avg_sub, 4),
            confidence=round(min(abs(avg_pol) * 3, 1.0), 4),
            relevant_sentences=sentences[:5],
        )

    def _extract_context_sentences(
        self, text: str, hotel_aliases: list[str], window: int = 2
    ) -> list[str]:
        sentences = _split_sentences(text)
        norm_aliases = [a.lower() for a in hotel_aliases]
        result = []
        for i, sent in enumerate(sentences):
            if any(alias in sent.lower() for alias in norm_aliases):
                start = max(0, i - window)
                end = min(len(sentences), i + window + 1)
                result.extend(sentences[start:end])
        return list(dict.fromkeys(result))  # deduplica preservando orden

    def _italian_boost(self, text: str) -> float:
        text_lower = text.lower()
        delta = 0.0
        for term, boost in ITALIAN_HOTEL_TERMS.items():
            if term in text_lower:
                delta += boost
        return max(-0.3, min(0.3, delta))
