from pydantic import BaseModel


class ExcelReportConfig(BaseModel):
    output_path: str
    include_charts: bool = True
    include_raw_responses: bool = True
    sheet_configs: dict[str, bool] = {
        "Executive Dashboard": True,
        "Platform Detail": True,
        "Query Results": True,
        "Competitor Map": True,
        "Area Visibility": True,
        "Sentiment Analysis": True,
        "Recommendations": True,
    }


class Competitor(BaseModel):
    id: str
    name: str
    location: str
    category: str
    aliases: list[str]


class CompetitorMention(BaseModel):
    competitor_id: str
    competitor_name: str
    query_id: str
    platform: str
    position_in_list: int | None
    co_mentioned_with_hotel: bool


class CompetitorAnalysis(BaseModel):
    competitor_id: str
    competitor_name: str
    mention_count_total: int
    mention_count_per_platform: dict[str, int]
    co_mentioned_with_hotel: int
    mentioned_instead_of_hotel: int
    avg_position: float | None
    threat_level: str  # "high" | "medium" | "low"
