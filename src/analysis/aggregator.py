import json
import re
import unicodedata
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from src.analysis.competitor import CompetitorAnalyzer
from src.analysis.ranking import RankingExtractor
from src.analysis.sentiment import SentimentAnalyzer
from src.analysis.visibility import VisibilityAnalyzer, _normalize
from src.models.report import Competitor, CompetitorAnalysis, CompetitorMention
from src.models.response import (
    NormalizedResponse,
    PlatformName,
    RawPlatformResponse,
    ResponseStatus,
)
from src.models.scoring import (
    OverallReport,
    PlatformSummaryScore,
    SentimentLabel,
    SentimentScore,
    VisibilityScore,
)


class ResultAggregator:
    """Combina todos los análisis en el OverallReport final."""

    def __init__(
        self,
        hotel_config: dict,
        competitors: list[Competitor],
    ) -> None:
        self._hotel_config = hotel_config
        self._aliases = hotel_config.get("aliases", [])
        self._area_keywords = hotel_config.get("keywords", {}).get("area", [])
        self._visibility = VisibilityAnalyzer(hotel_config)
        self._sentiment = SentimentAnalyzer()
        self._ranking = RankingExtractor()
        self._competitor = CompetitorAnalyzer(competitors)

    def process_all_responses(
        self, raw_responses: list[RawPlatformResponse]
    ) -> tuple[
        OverallReport,
        list[NormalizedResponse],
        list[VisibilityScore],
        list[SentimentScore],
        list[CompetitorAnalysis],
    ]:
        successful = [r for r in raw_responses if r.status == ResponseStatus.SUCCESS]

        # 1. Normalizar respuestas
        normalized = [self._normalize_response(r) for r in successful]
        raw_text_map = {r.id: r.response_text for r in successful}

        # 2. Visibility scores
        vis_scores = self._visibility.batch_analyze(normalized, raw_text_map)

        # Enrich visibility scores with geo accuracy and share of voice
        ranking = RankingExtractor()
        for vs, norm in zip(vis_scores, normalized):
            raw_text = raw_text_map.get(norm.raw_response_id, "")
            if vs.hotel_mentioned:
                vs.geographic_accuracy = self._visibility.geographic_accuracy(raw_text, True)
                sov = ranking.share_of_voice(raw_text, self._aliases)
                vs.share_of_voice = sov["share_of_voice"]
                vs.total_hotels_in_list = sov["total_hotels_in_list"]

        # 3. Sentiment scores
        sent_scores = [
            self._sentiment.analyze(
                norm,
                raw_text_map.get(norm.raw_response_id, ""),
                self._aliases,
            )
            for norm in normalized
        ]

        # 4. Competitor mentions
        vis_by_query: dict[str, bool] = {
            vs.query_id + vs.platform.value: vs.hotel_mentioned for vs in vis_scores
        }
        all_mentions: list[CompetitorMention] = []
        for norm in normalized:
            hotel_found = vis_by_query.get(norm.query_id + norm.platform.value, False)
            mentions = self._competitor.analyze_response(
                norm, raw_text_map.get(norm.raw_response_id, ""), hotel_found
            )
            all_mentions.extend(mentions)

        total_queries = len(successful)
        competitor_analyses = self._competitor.aggregate_competitor_analysis(
            all_mentions, total_queries
        )

        # 5. Métricas por plataforma
        platform_scores = self._build_platform_scores(
            normalized, vis_scores, sent_scores, all_mentions, raw_responses
        )

        # 6. Métricas globales
        total_vis = [vs for vs in vis_scores if vis_by_query.get(vs.query_id + vs.platform.value, False)]
        global_vis_rate = (
            len([vs for vs in vis_scores if vs.hotel_mentioned]) / len(vis_scores)
            if vis_scores else 0.0
        )

        all_polarities = [s.polarity for s in sent_scores if s.label != SentimentLabel.NOT_MENTIONED]
        avg_pol = sum(all_polarities) / len(all_polarities) if all_polarities else 0.0
        global_sentiment = (
            SentimentLabel.POSITIVE if avg_pol > 0.1
            else SentimentLabel.NEGATIVE if avg_pol < -0.1
            else SentimentLabel.NEUTRAL
        )

        # 7. Área keywords
        area_counter: Counter = Counter()
        for norm in normalized:
            for kw in norm.area_keywords_found:
                area_counter[kw] += 1
        top_keywords = area_counter.most_common(10)

        # 8. Mejor/peor plataforma
        sorted_ps = sorted(platform_scores, key=lambda p: p.avg_visibility_score, reverse=True)
        best = sorted_ps[0].platform.value if sorted_ps else "N/A"
        worst = sorted_ps[-1].platform.value if sorted_ps else "N/A"

        # 9. Recomendaciones
        recommendations = self._generate_recommendations(platform_scores, competitor_analyses)

        report = OverallReport(
            hotel_name=self._hotel_config.get("name", "Hotel"),
            report_date=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
            total_platforms=len(set(r.platform for r in raw_responses)),
            total_queries=len(raw_responses),
            global_visibility_rate=round(global_vis_rate, 4),
            global_sentiment=global_sentiment,
            platform_scores=platform_scores,
            best_performing_platform=best,
            worst_performing_platform=worst,
            top_area_keywords=top_keywords,
            recommendations=recommendations,
        )

        return report, normalized, vis_scores, sent_scores, competitor_analyses

    def _normalize_response(self, raw: RawPlatformResponse) -> NormalizedResponse:
        text = raw.response_text
        norm_text = _normalize(text)
        norm_aliases = [_normalize(a) for a in self._aliases]

        mentioned = any(alias in norm_text for alias in norm_aliases)
        count = sum(norm_text.count(alias) for alias in norm_aliases)
        found_names = [a for a in self._aliases if _normalize(a) in norm_text]

        area_found = [kw for kw in self._area_keywords if kw.lower() in norm_text]

        cited_urls = re.findall(r'https?://[^\s\)\]\"\']+', text)

        try:
            from langdetect import detect
            lang = detect(text) if text.strip() else "unknown"
        except Exception:
            lang = "unknown"

        from src.models.query import QueryCategory
        # Determinar categoría desde el query_id prefix
        prefix = raw.query_id[:2]
        cat_map = {"DH": QueryCategory.DIRECT_HOTEL, "AQ": QueryCategory.AREA_QUERIES,
                   "CC": QueryCategory.COMPETITOR_COMPARISON, "EB": QueryCategory.EXPERIENCE_BASED,
                   "SP": QueryCategory.SOCIAL_PROOF}
        category = cat_map.get(prefix, QueryCategory.DIRECT_HOTEL)

        return NormalizedResponse(
            raw_response_id=raw.id,
            platform=raw.platform,
            query_id=raw.query_id,
            query_category=category,
            hotel_mentioned=mentioned,
            hotel_mention_count=count,
            mention_positions=[],
            extracted_hotel_names=found_names,
            competitor_mentions=[],
            area_keywords_found=area_found,
            language_detected=lang,
            word_count=len(text.split()),
            timestamp=raw.timestamp,
            cited_urls=cited_urls,
        )

    def _build_platform_scores(
        self,
        normalized: list[NormalizedResponse],
        vis_scores: list[VisibilityScore],
        sent_scores: list[SentimentScore],
        mentions: list[CompetitorMention],
        all_raw: list[RawPlatformResponse],
    ) -> list[PlatformSummaryScore]:
        platforms = set(r.platform for r in all_raw)
        result = []
        for platform in platforms:
            p_raw = [r for r in all_raw if r.platform == platform]
            p_vis = [vs for vs in vis_scores if vs.platform == platform]
            p_sent = [ss for ss in sent_scores if ss.platform == platform]
            p_mentions = [m for m in mentions if m.platform == platform.value]

            vis_rate = (
                len([v for v in p_vis if v.hotel_mentioned]) / len(p_vis)
                if p_vis else 0.0
            )
            avg_vis = (
                sum(v.score for v in p_vis) / len(p_vis) if p_vis else 0.0
            )
            p_sent_real = [s for s in p_sent if s.label != SentimentLabel.NOT_MENTIONED]
            avg_pol = (
                sum(s.polarity for s in p_sent_real) / len(p_sent_real)
                if p_sent_real else 0.0
            )

            if avg_pol > 0.1:
                dom_sent = SentimentLabel.POSITIVE
            elif avg_pol < -0.1:
                dom_sent = SentimentLabel.NEGATIVE
            else:
                dom_sent = SentimentLabel.NEUTRAL

            positions = [v.position_in_list for v in p_vis if v.position_in_list]
            avg_pos = sum(positions) / len(positions) if positions else None

            co_occur = len([m for m in p_mentions if m.co_mentioned_with_hotel])
            co_rate = co_occur / max(len(p_raw), 1)

            top_comps = [m.competitor_name for m in p_mentions]
            top_comps_unique = list(dict.fromkeys(top_comps))[:3]

            geo_accs = [v.geographic_accuracy for v in p_vis if v.geographic_accuracy is not None]
            avg_geo = round(sum(geo_accs) / len(geo_accs), 2) if geo_accs else None
            first_rate = len([v for v in p_vis if v.is_first_mentioned]) / len(p_vis) if p_vis else 0.0

            result.append(
                PlatformSummaryScore(
                    platform=platform,
                    total_queries=len(p_raw),
                    successful_queries=len([r for r in p_raw if r.status == ResponseStatus.SUCCESS]),
                    visibility_rate=round(vis_rate, 4),
                    avg_visibility_score=round(avg_vis, 4),
                    avg_sentiment_polarity=round(avg_pol, 4),
                    dominant_sentiment=dom_sent,
                    avg_position_in_list=round(avg_pos, 2) if avg_pos else None,
                    competitor_co_occurrence_rate=round(co_rate, 4),
                    top_competitors_mentioned=top_comps_unique,
                    avg_geographic_accuracy=avg_geo,
                    first_mention_rate=round(first_rate, 4),
                )
            )
        return result

    def _generate_recommendations(
        self,
        platform_scores: list[PlatformSummaryScore],
        competitor_analyses: list[CompetitorAnalysis],
    ) -> list[str]:
        recs = []
        for ps in platform_scores:
            plat = ps.platform.value.capitalize()
            if ps.visibility_rate == 0.0:
                recs.append(
                    f"[CRITICO] {plat}: visibilità 0% — nessuna menzione rilevata. "
                    "Creare contenuti SEO ottimizzati, schede su directory di viaggio "
                    "e citazioni su riviste specializzate per questa piattaforma."
                )
            elif ps.visibility_rate < 0.15:
                recs.append(
                    f"[URGENTE] {plat}: visibilità {ps.visibility_rate:.0%} (1-2 menzioni su 20 query). "
                    "L'hotel è quasi invisibile. Priorità: ottimizzare presenza su "
                    "TripAdvisor, Booking, articoli di viaggio indicizzati da questa AI."
                )
            elif ps.visibility_rate < 0.35:
                recs.append(
                    f"[IMPORTANTE] {plat}: visibilità {ps.visibility_rate:.0%}. "
                    "Rafforzare la presenza con recensioni e menzioni su media specializzati."
                )
            if ps.avg_sentiment_polarity < -0.05:
                recs.append(
                    f"[URGENTE] {plat}: sentimento negativo ({ps.avg_sentiment_polarity:.2f}). "
                    "Rispondere alle recensioni negative e aggiornare il profilo nelle directory."
                )
            if ps.avg_position_in_list and ps.avg_position_in_list > 5:
                recs.append(
                    f"[MIGLIORAMENTO] {plat}: posizione media nelle liste {ps.avg_position_in_list:.1f}. "
                    "Aumentare le citazioni in articoli di riferimento per migliorare il ranking nelle IA."
                )

        for ca in competitor_analyses[:3]:
            if ca.threat_level == "high":
                recs.append(
                    f"[CONCORRENZA] '{ca.competitor_name}' appare {ca.mention_count_total} volte "
                    f"({ca.mentioned_instead_of_hotel} senza l'hotel). Analizzare la strategia "
                    "di contenuto e differenziazione del concorrente."
                )

        if not recs:
            recs.append(
                "L'hotel ha una buona visibilità generale. Mantenere la strategia attuale e "
                "monitorare i cambiamenti su base trimestrale."
            )
        return recs

    def export_to_json(
        self,
        report: OverallReport,
        raw_responses: list[RawPlatformResponse],
        output_path: str,
    ) -> None:
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        data = {
            "report": report.model_dump(),
            "raw_responses": [r.model_dump(mode="json") for r in raw_responses],
        }
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2, default=str)
