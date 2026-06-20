from enum import Enum

from pydantic import BaseModel, Field

from src.models.response import PlatformName


class SentimentLabel(str, Enum):
    POSITIVE = "positive"
    NEUTRAL = "neutral"
    NEGATIVE = "negative"
    NOT_MENTIONED = "not_mentioned"


class VisibilityScore(BaseModel):
    query_id: str
    platform: PlatformName
    score: float = Field(..., ge=0.0, le=1.0)
    hotel_mentioned: bool
    mention_type: str  # "direct" | "alias" | "brand" | "none"
    position_in_list: int | None
    is_first_mentioned: bool
    geographic_accuracy: float | None = None   # 1.0=correct, 0.5=unknown, 0.0=wrong
    share_of_voice: float | None = None         # 1/N where N=total hotels in list
    total_hotels_in_list: int = 0


class SentimentScore(BaseModel):
    query_id: str
    platform: PlatformName
    label: SentimentLabel
    polarity: float = Field(..., ge=-1.0, le=1.0)
    subjectivity: float = Field(..., ge=0.0, le=1.0)
    confidence: float = Field(..., ge=0.0, le=1.0)
    relevant_sentences: list[str]


class PlatformSummaryScore(BaseModel):
    platform: PlatformName
    total_queries: int
    successful_queries: int
    visibility_rate: float
    avg_visibility_score: float
    avg_sentiment_polarity: float
    dominant_sentiment: SentimentLabel
    avg_position_in_list: float | None
    competitor_co_occurrence_rate: float
    top_competitors_mentioned: list[str]
    avg_geographic_accuracy: float | None = None
    first_mention_rate: float = 0.0              # % of times hotel is first in list


class OverallReport(BaseModel):
    hotel_name: str
    report_date: str
    total_platforms: int
    total_queries: int
    global_visibility_rate: float
    global_sentiment: SentimentLabel
    platform_scores: list[PlatformSummaryScore]
    best_performing_platform: str
    worst_performing_platform: str
    top_area_keywords: list[tuple[str, int]]
    recommendations: list[str]
