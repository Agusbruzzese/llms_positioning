import re

from src.models.report import Competitor, CompetitorAnalysis, CompetitorMention
from src.models.response import NormalizedResponse


class CompetitorAnalyzer:
    """Detecta menciones de competidores y analiza co-ocurrencia con el hotel objetivo."""

    def __init__(self, competitors: list[Competitor]) -> None:
        self._competitors = competitors
        # Compilar patrones para cada competidor
        self._patterns: dict[str, list[re.Pattern]] = {}
        for comp in competitors:
            patterns = []
            for alias in [comp.name] + comp.aliases:
                escaped = re.escape(alias.lower())
                patterns.append(re.compile(escaped))
            self._patterns[comp.id] = patterns

    def analyze_response(
        self,
        response: NormalizedResponse,
        raw_text: str,
        hotel_mentioned: bool,
    ) -> list[CompetitorMention]:
        norm_text = raw_text.lower()
        mentions = []
        for comp in self._competitors:
            found = any(
                pat.search(norm_text) for pat in self._patterns[comp.id]
            )
            if found:
                mentions.append(
                    CompetitorMention(
                        competitor_id=comp.id,
                        competitor_name=comp.name,
                        query_id=response.query_id,
                        platform=response.platform.value,
                        position_in_list=None,  # se podría extender con RankingExtractor
                        co_mentioned_with_hotel=hotel_mentioned,
                    )
                )
        return mentions

    def aggregate_competitor_analysis(
        self, all_mentions: list[CompetitorMention], total_queries: int
    ) -> list[CompetitorAnalysis]:
        summary: dict[str, dict] = {}

        for mention in all_mentions:
            cid = mention.competitor_id
            if cid not in summary:
                summary[cid] = {
                    "name": mention.competitor_name,
                    "total": 0,
                    "per_platform": {},
                    "co_mentioned": 0,
                    "instead_of": 0,
                    "positions": [],
                }
            summary[cid]["total"] += 1
            plat = mention.platform
            summary[cid]["per_platform"][plat] = (
                summary[cid]["per_platform"].get(plat, 0) + 1
            )
            if mention.co_mentioned_with_hotel:
                summary[cid]["co_mentioned"] += 1
            else:
                summary[cid]["instead_of"] += 1
            if mention.position_in_list:
                summary[cid]["positions"].append(mention.position_in_list)

        results = []
        for cid, data in summary.items():
            instead_rate = data["instead_of"] / max(total_queries, 1)
            if instead_rate > 0.5:
                threat = "high"
            elif instead_rate > 0.25:
                threat = "medium"
            else:
                threat = "low"

            avg_pos = (
                sum(data["positions"]) / len(data["positions"])
                if data["positions"] else None
            )
            results.append(
                CompetitorAnalysis(
                    competitor_id=cid,
                    competitor_name=data["name"],
                    mention_count_total=data["total"],
                    mention_count_per_platform=data["per_platform"],
                    co_mentioned_with_hotel=data["co_mentioned"],
                    mentioned_instead_of_hotel=data["instead_of"],
                    avg_position=round(avg_pos, 2) if avg_pos else None,
                    threat_level=threat,
                )
            )

        return sorted(results, key=lambda x: x.mention_count_total, reverse=True)
