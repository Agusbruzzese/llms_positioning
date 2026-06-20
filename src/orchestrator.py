import asyncio
import os
from typing import Callable

from rich.progress import Progress, TaskID

from src.adapters.anthropic_adapter import AnthropicAdapter
from src.adapters.base import BaseAdapter
from src.adapters.copilot_adapter import CopilotAdapter
from src.adapters.gemini_adapter import GeminiAdapter
from src.adapters.metaai_adapter import MetaAIAdapter
from src.adapters.mistral_adapter import MistralAdapter
from src.adapters.ollama_adapter import OllamaAdapter
from src.adapters.openai_adapter import OpenAIAdapter
from src.adapters.openrouter_adapter import OpenRouterAdapter
from src.adapters.perplexity_adapter import PerplexityAdapter
from src.analysis.aggregator import ResultAggregator
from src.logger import AuditLogger
from src.models.query import QueryTemplate
from src.models.report import Competitor, CompetitorAnalysis
from src.models.response import NormalizedResponse, RawPlatformResponse
from src.models.scoring import OverallReport, SentimentScore, VisibilityScore


class AnalysisOrchestrator:
    def __init__(
        self,
        settings: dict,
        queries: list[QueryTemplate],
        competitors: list[Competitor],
        logger: AuditLogger,
    ) -> None:
        self._settings = settings
        self._queries = queries
        self._competitors = competitors
        self._logger = logger
        self._log = logger.get_logger("orchestrator")
        hotel_config = settings.get("app", {}).get("target_hotel", {})
        self._aggregator = ResultAggregator(hotel_config, competitors)

    async def run(
        self,
        progress: Progress,
        selected_platforms: list[str] | None = None,
        selected_categories: list[str] | None = None,
        dry_run: bool = False,
        model_overrides: dict[str, str] | None = None,
    ) -> tuple[
        OverallReport,
        list[RawPlatformResponse],
        list[NormalizedResponse],
        list[VisibilityScore],
        list[SentimentScore],
        list[CompetitorAnalysis],
    ]:
        adapters = self._create_adapters(model_overrides=model_overrides)

        if selected_platforms:
            adapters = {k: v for k, v in adapters.items() if k in selected_platforms}

        filtered_queries = self._queries
        if selected_categories:
            filtered_queries = [q for q in self._queries if q.category.value in selected_categories]

        if dry_run:
            self._log.info(
                f"[PROVA SECCA] Piattaforme: {list(adapters.keys())} | "
                f"Query: {len(filtered_queries)} | "
                f"Chiamate totali: {len(adapters) * len(filtered_queries)}"
            )
            return None, [], [], [], [], []

        self._log.info(
            f"Avvio analisi: {len(adapters)} piattaforme × "
            f"{len(filtered_queries)} query = {len(adapters) * len(filtered_queries)} chiamate"
        )

        # Crear task de progreso por plataforma
        tasks: dict[str, TaskID] = {}
        for name in adapters:
            tasks[name] = progress.add_task(
                f"[cyan]{name.capitalize()}",
                total=len(filtered_queries),
            )

        # Ejecutar todas las plataformas en paralelo
        coros = [
            self._run_platform(adapter, filtered_queries, progress, tasks[name])
            for name, adapter in adapters.items()
        ]
        results = await asyncio.gather(*coros, return_exceptions=True)

        all_raw: list[RawPlatformResponse] = []
        for r in results:
            if isinstance(r, list):
                all_raw.extend(r)
            elif isinstance(r, Exception):
                self._log.error(f"Platform error: {r}")

        # Análisis
        report, normalized, vis_scores, sent_scores, comp_analyses = (
            self._aggregator.process_all_responses(all_raw)
        )
        return report, all_raw, normalized, vis_scores, sent_scores, comp_analyses

    async def _run_platform(
        self,
        adapter: BaseAdapter,
        queries: list[QueryTemplate],
        progress: Progress,
        task_id: TaskID,
    ) -> list[RawPlatformResponse]:
        sem = asyncio.Semaphore(3)
        results = []
        result_lock = asyncio.Lock()
        log = self._logger.get_logger(f"adapter.{adapter.platform_name.value}")

        async def _run_one(qt: QueryTemplate) -> None:
            async with sem:
                try:
                    resp = await adapter.query(qt)
                    async with result_lock:
                        results.append(resp)
                    self._logger.log_query_event(
                        adapter.platform_name.value, qt.id, resp.status.value, resp.latency_ms
                    )
                except Exception as e:
                    log.warning(f"Query {qt.id} failed: {e}")
                    self._logger.log_api_error(adapter.platform_name.value, e, 0)
                finally:
                    progress.advance(task_id)

        await asyncio.gather(*[_run_one(qt) for qt in queries])
        return results

    # Mappa delle piattaforme AI reali via OpenRouter
    _OPENROUTER_DEFAULT_MODELS: dict[str, str] = {
        "chatgpt":         "openai/gpt-4o-mini",
        "claude_ai":       "anthropic/claude-3-haiku",
        "gemini_ai":       "google/gemini-2.5-flash-lite",
        "meta_ai":         "meta-llama/llama-3.3-70b-instruct",
        "mistral_ai":      "mistralai/mistral-small-3.2-24b-instruct",
        "deepseek":        "deepseek/deepseek-chat-v3-0324",
        "perplexity_ai":   "perplexity/sonar",
        "cohere":          "cohere/command-r7b-12-2024",
        "qwen":            "qwen/qwen-2.5-72b-instruct",
        "grok":            "x-ai/grok-3-mini-beta",
        "phi":             "microsoft/phi-4",
        "nous_hermes":     "nousresearch/hermes-3-llama-3.1-70b",
        "nvidia_nemotron": "nvidia/llama-3.1-nemotron-70b-instruct",
        "amazon_nova":     "amazon/nova-lite-v1",
        "yi_large":        "01-ai/yi-large",
        "gemma":           "google/gemma-3-27b-it",
        "llama_vision":    "meta-llama/llama-3.2-11b-vision-instruct",
    }

    def _create_adapters(self, model_overrides: dict[str, str] | None = None) -> dict[str, BaseAdapter]:
        from src.models.response import PlatformName as PN

        platform_cfg = self._settings.get("platforms", {})
        adapters: dict[str, BaseAdapter] = {}
        openrouter_key = os.getenv("OPENROUTER_API_KEY", "")
        model_overrides = model_overrides or {}

        # Piattaforme legacy con adapter dedicato
        legacy_factories = {
            "openai": lambda cfg: OpenAIAdapter(
                api_key=os.getenv("OPENAI_API_KEY", ""),
                model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
                rate_limit_rpm=cfg.get("rate_limit_rpm", 60),
                timeout=cfg.get("timeout", 45),
            ),
            "anthropic": lambda cfg: AnthropicAdapter(
                api_key=os.getenv("ANTHROPIC_API_KEY", ""),
                model=os.getenv("ANTHROPIC_MODEL", "claude-haiku-4-5-20251001"),
                rate_limit_rpm=cfg.get("rate_limit_rpm", 50),
                timeout=cfg.get("timeout", 45),
            ),
            "gemini": lambda cfg: GeminiAdapter(
                api_key=os.getenv("GOOGLE_API_KEY", ""),
                model=os.getenv("GEMINI_MODEL", "gemini-2.0-flash-lite"),
                rate_limit_rpm=cfg.get("rate_limit_rpm", 4),
                timeout=cfg.get("timeout", 60),
            ),
            "perplexity": lambda cfg: PerplexityAdapter(
                api_key=os.getenv("PERPLEXITY_API_KEY", ""),
                model=os.getenv("PERPLEXITY_MODEL", "llama-3.1-sonar-small-128k-online"),
                rate_limit_rpm=cfg.get("rate_limit_rpm", 20),
                timeout=cfg.get("timeout", 60),
            ),
            "mistral": lambda cfg: MistralAdapter(
                api_key=os.getenv("MISTRAL_API_KEY", ""),
                model=os.getenv("MISTRAL_MODEL", "mistral-small-latest"),
                rate_limit_rpm=cfg.get("rate_limit_rpm", 60),
                timeout=cfg.get("timeout", 45),
            ),
            "copilot": lambda cfg: CopilotAdapter(
                api_key=os.getenv("BING_SEARCH_API_KEY", ""),
                mode=os.getenv("COPILOT_MODE", "bing_search_api"),
                rate_limit_rpm=cfg.get("rate_limit_rpm", 10),
                timeout=cfg.get("timeout", 30),
            ),
            "metaai": lambda cfg: MetaAIAdapter(
                rate_limit_rpm=cfg.get("rate_limit_rpm", 5),
                timeout=cfg.get("timeout", 30),
            ),
            "openrouter": lambda cfg: OpenRouterAdapter(
                api_key=openrouter_key,
                model=os.getenv("OPENROUTER_MODEL", "openai/gpt-4o-mini"),
                rate_limit_rpm=cfg.get("rate_limit_rpm", 60),
                timeout=cfg.get("timeout", 45),
            ),
            "ollama": lambda cfg: OllamaAdapter(
                model=os.getenv("OLLAMA_MODEL", "DevTester:latest"),
                rate_limit_rpm=cfg.get("rate_limit_rpm", 30),
                timeout=cfg.get("timeout", 120),
            ),
        }

        for name, factory in legacy_factories.items():
            cfg = platform_cfg.get(name, {})
            if not cfg.get("enabled", False):
                self._log.info(f"Piattaforma {name} disabilitata nella configurazione")
                continue
            try:
                adapters[name] = factory(cfg)
            except Exception as e:
                self._log.warning(f"Impossibile inizializzare {name}: {e}")

        # Piattaforme AI reali via OpenRouter
        platform_enum_map = {
            "chatgpt":         PN.CHATGPT,
            "claude_ai":       PN.CLAUDE_AI,
            "gemini_ai":       PN.GEMINI_AI,
            "meta_ai":         PN.META_AI,
            "mistral_ai":      PN.MISTRAL_AI,
            "deepseek":        PN.DEEPSEEK,
            "perplexity_ai":   PN.PERPLEXITY_AI,
            "cohere":          PN.COHERE,
            "qwen":            PN.QWEN,
            "grok":            PN.GROK,
            "phi":             PN.PHI,
            "nous_hermes":     PN.NOUS_HERMES,
            "nvidia_nemotron": PN.NVIDIA_NEMOTRON,
            "amazon_nova":     PN.AMAZON_NOVA,
            "yi_large":        PN.YI_LARGE,
            "gemma":           PN.GEMMA,
            "llama_vision":    PN.LLAMA_VISION,
        }

        default_models = self._OPENROUTER_DEFAULT_MODELS

        for name, platform_name_enum in platform_enum_map.items():
            cfg = platform_cfg.get(name, {})
            if not cfg.get("enabled", False):
                self._log.info(f"Piattaforma {name} disabilitata nella configurazione")
                continue
            model = model_overrides.get(name) or cfg.get("openrouter_model", default_models.get(name, "openai/gpt-4o-mini"))
            try:
                adapters[name] = OpenRouterAdapter(
                    api_key=openrouter_key,
                    model=model,
                    platform_name_override=platform_name_enum,
                    rate_limit_rpm=cfg.get("rate_limit_rpm", 30),
                    timeout=cfg.get("timeout", 45),
                )
                self._log.info(f"Piattaforma {name} → {model}")
            except Exception as e:
                self._log.warning(f"Impossibile inizializzare {name}: {e}")

        return adapters

    def estimate_cost(self) -> dict[str, float]:
        cost_per_1k_input = {
            # legacy diretti
            "openai": 0.00015,
            "openrouter": 0.00015,
            "anthropic": 0.00025,
            "gemini": 0.0,
            "ollama": 0.0,
            "perplexity": 0.0002,
            "mistral": 0.0002,
            "copilot": 0.0,
            "metaai": 0.0,
            # piattaforme OpenRouter
            "chatgpt":         0.00015,    # gpt-4o-mini $0.15/1M
            "claude_ai":       0.00025,    # claude-3-haiku $0.25/1M
            "gemini_ai":       0.0001,     # gemini-2.5-flash-lite $0.10/1M
            "meta_ai":         0.0,        # llama-3.3-70b GRATIS
            "mistral_ai":      0.000075,   # mistral-small $0.075/1M
            "deepseek":        0.0002,     # deepseek-v3 $0.20/1M
            "perplexity_ai":   0.001,      # sonar $1.00/1M
            "cohere":          0.0000375,  # command-r7b $0.0375/1M
            "qwen":            0.00036,    # qwen-2.5-72b $0.36/1M
            "grok":            0.0003,     # grok-3-mini $0.30/1M
            "phi":             0.000065,   # phi-4 $0.065/1M
            "nous_hermes":     0.0,        # hermes-3-70b GRATIS
            "nvidia_nemotron": 0.0,        # nemotron-70b GRATIS
            "amazon_nova":     0.00006,    # nova-lite $0.06/1M
            "yi_large":        0.0003,     # yi-large $0.30/1M
            "gemma":           0.0001,     # gemma-3-27b $0.10/1M
            "llama_vision":    0.0,        # llama-3.2-11b GRATIS
        }
        avg_tokens_per_query = 200
        result = {}
        for name, cost in cost_per_1k_input.items():
            usd = (avg_tokens_per_query / 1000) * cost * len(self._queries)
            result[name] = round(usd, 4)
        result["TOTAL"] = round(sum(result.values()), 4)
        return result
