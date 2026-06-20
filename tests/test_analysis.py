from datetime import datetime, timezone

from src.analysis.ranking import RankingExtractor
from src.analysis.sentiment import SentimentAnalyzer
from src.analysis.visibility import VisibilityAnalyzer
from src.models.query import QueryCategory
from src.models.response import NormalizedResponse, PlatformName
from src.models.scoring import SentimentLabel

HOTEL_CONFIG = {
    "name": "Relais Sant'Uffizio",
    "aliases": ["Relais Sant'Uffizio", "Relais Sant’Uffizio", "Sant'Uffizio", "Sant Uffizio"],
    "keywords": {"primary": ["relais sant'uffizio", "ldc hotels italy"], "area": ["piemonte", "langhe"]},
}


def _make_norm(query_id="DH001", mentioned=True, platform=PlatformName.OPENAI):
    return NormalizedResponse(
        raw_response_id="test-id",
        platform=platform,
        query_id=query_id,
        query_category=QueryCategory.DIRECT_HOTEL,
        hotel_mentioned=mentioned,
        hotel_mention_count=1 if mentioned else 0,
        mention_positions=[],
        extracted_hotel_names=[],
        competitor_mentions=[],
        area_keywords_found=[],
        language_detected="it",
        word_count=100,
        timestamp=datetime.now(timezone.utc),
    )


class TestVisibilityAnalyzer:
    def setup_method(self):
        self.analyzer = VisibilityAnalyzer(HOTEL_CONFIG)

    def test_detects_direct_mention(self):
        norm = _make_norm(mentioned=True)
        text = "Il miglior hotel della zona è il Relais Sant'Uffizio, situato nel cuore del Monferrato."
        score = self.analyzer.analyze(norm, text)
        assert score.hotel_mentioned is True
        assert score.mention_type == "direct"
        assert score.score > 0

    def test_detects_typographic_apostrophe(self):
        norm = _make_norm(mentioned=True)
        text = "Consiglio il Relais Sant’Uffizio per un weekend romantico."
        score = self.analyzer.analyze(norm, text)
        assert score.hotel_mentioned is True

    def test_no_mention(self):
        norm = _make_norm(mentioned=False)
        text = "Il Boscareto Resort è uno dei migliori hotel di lusso in Piemonte."
        score = self.analyzer.analyze(norm, text)
        assert score.hotel_mentioned is False
        assert score.score == 0.0

    def test_first_position_in_numbered_list(self):
        norm = _make_norm(mentioned=True)
        text = (
            "I migliori hotel in Piemonte:\n"
            "1. Relais Sant'Uffizio — eccellente spa e cucina\n"
            "2. Boscareto Resort\n"
            "3. Castello di Guarene\n"
        )
        score = self.analyzer.analyze(norm, text)
        assert score.position_in_list == 1
        assert score.is_first_mentioned is True

    def test_third_position_in_list(self):
        norm = _make_norm(mentioned=True)
        text = (
            "1. Boscareto Resort\n"
            "2. Castello di Guarene\n"
            "3. Relais Sant'Uffizio\n"
        )
        score = self.analyzer.analyze(norm, text)
        assert score.position_in_list == 3


class TestRankingExtractor:
    def setup_method(self):
        self.extractor = RankingExtractor()
        self.aliases = ["Relais Sant'Uffizio", "Sant'Uffizio"]

    def test_numbered_list_position_1(self):
        text = "1. Relais Sant'Uffizio\n2. Boscareto\n3. Guarene"
        result = self.extractor.extract_ranking(text, self.aliases)
        assert result["position"] == 1
        assert result["list_type"] == "numbered"

    def test_bullet_list(self):
        text = "- Boscareto Resort\n- Sant'Uffizio\n- Villa Tiboldi"
        result = self.extractor.extract_ranking(text, self.aliases)
        assert result["position"] == 2
        assert result["list_type"] == "bullets"

    def test_not_found(self):
        text = "Il Boscareto e il Castello di Guarene sono ottimi."
        result = self.extractor.extract_ranking(text, self.aliases)
        assert result["position"] is None
        assert result["list_type"] == "not_found"


class TestSentimentAnalyzer:
    def setup_method(self):
        self.analyzer = SentimentAnalyzer()
        self.aliases = ["Relais Sant'Uffizio", "Sant'Uffizio"]

    def test_positive_text(self):
        norm = _make_norm(mentioned=True)
        text = "Il Relais Sant'Uffizio è eccellente, lussuoso e magnifico. Assolutamente consigliato."
        score = self.analyzer.analyze(norm, text, self.aliases)
        assert score.label == SentimentLabel.POSITIVE
        assert score.polarity > 0

    def test_not_mentioned(self):
        norm = _make_norm(mentioned=False)
        text = "Il Boscareto è un ottimo hotel."
        score = self.analyzer.analyze(norm, text, self.aliases)
        assert score.label == SentimentLabel.NOT_MENTIONED

    def test_italian_boost_positive_terms(self):
        norm = _make_norm(mentioned=True)
        text = "Sant'Uffizio: eccellente, raffinato, elegante, incantevole, imperdibile."
        score = self.analyzer.analyze(norm, text, self.aliases)
        assert score.polarity > 0.1
