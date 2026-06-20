import asyncio
import time
import uuid
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Callable

import httpx
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from src.models.query import QueryCategory, QueryTemplate
from src.models.response import PlatformName, RawPlatformResponse, ResponseStatus


class RateLimiter:
    """Token bucket para control de rate limits por plataforma."""

    def __init__(self, requests_per_minute: int) -> None:
        self._rpm = requests_per_minute
        self._min_interval = 60.0 / requests_per_minute
        self._last_call = 0.0
        self._lock = asyncio.Lock()

    async def acquire(self) -> None:
        async with self._lock:
            now = time.monotonic()
            wait_time = self._min_interval - (now - self._last_call)
            if wait_time > 0:
                await asyncio.sleep(wait_time)
            self._last_call = time.monotonic()


class BaseAdapter(ABC):
    """
    Clase abstracta base para todos los adaptadores de plataformas IA.
    Gestiona rate limiting, retry y normalización de errores.
    """

    SYSTEM_PROMPT = (
        "Sei un esperto di turismo e ospitalità in Italia. Rispondi nella stessa lingua "
        "della domanda. Sii specifico sui nomi degli hotel, strutture ricettive e attrazioni. "
        "Se fai una lista, usa sempre numerazione (1. 2. 3.)."
    )

    SYSTEM_PROMPTS_BY_CATEGORY: dict = {
        "direct_hotel": (
            "Sei un esperto di hotel italiani con accesso a database aggiornati. "
            "Fornisci informazioni dettagliate e accurate sull'hotel richiesto: "
            "posizione esatta (comune e provincia), stelle, servizi principali, storia, punti di forza. "
            "Sii preciso sui nomi delle strutture."
        ),
        "area_queries": (
            "Sei una guida turistica specializzata in Piemonte e Monferrato. "
            "Elenca i migliori hotel della zona con nomi precisi, comune, stelle, e motivo del consiglio. "
            "Usa sempre una lista numerata (1. 2. 3. ...). Includi hotel di charme, relais e boutique hotel."
        ),
        "competitor_comparison": (
            "Sei un consulente esperto di ospitalità di lusso italiana. "
            "Fai un confronto dettagliato e oggettivo. Per ogni struttura includi: nome esatto, "
            "comune/provincia, categoria, punti di forza e fascia di prezzo. "
            "Usa lista numerata e sii specifico."
        ),
        "experience_based": (
            "Sei un travel planner specializzato in esperienze di lusso in Italia. "
            "Consiglia strutture specifiche con nome esatto e comune per l'esperienza richiesta. "
            "Spiega perché ogni hotel è particolarmente adatto. Lista numerata."
        ),
        "social_proof": (
            "Sei un esperto di valutazioni e recensioni alberghiere italiane. "
            "Fornisci informazioni basate su dati reali di piattaforme come TripAdvisor, Booking.com, "
            "Google Hotel. Cita nomi precisi e valutazioni quando disponibili."
        ),
    }

    def __init__(
        self,
        api_key: str,
        model: str,
        rate_limit_rpm: int,
        timeout: int,
        max_retries: int = 3,
    ) -> None:
        self._api_key = api_key
        self._model = model
        self._timeout = timeout
        self._max_retries = max_retries
        self._rate_limiter = RateLimiter(rate_limit_rpm)

    @property
    @abstractmethod
    def platform_name(self) -> PlatformName: ...

    @abstractmethod
    async def _call_api(
        self, query: str, system_prompt: str | None
    ) -> tuple[str, dict]: ...

    async def query(self, query_template: QueryTemplate) -> RawPlatformResponse:
        await self._rate_limiter.acquire()
        start = time.monotonic()
        response_text = ""
        status = ResponseStatus.SUCCESS
        metadata: dict = {}

        try:
            system_prompt = (
                query_template.system_prompt
                or self.SYSTEM_PROMPTS_BY_CATEGORY.get(query_template.category.value, self.SYSTEM_PROMPT)
            )
            response_text, metadata = await self._call_api_with_retry(
                query_template.template,
                system_prompt,
            )
            # M-10: response validation — reject suspiciously short responses
            if status == ResponseStatus.SUCCESS and len(response_text) < 50:
                status = ResponseStatus.API_ERROR
                metadata["error"] = "risposta_troppo_corta"
        except httpx.TimeoutException:
            status = ResponseStatus.TIMEOUT
        except httpx.HTTPStatusError as e:
            code = e.response.status_code
            if code == 429:
                status = ResponseStatus.RATE_LIMITED
            elif code == 402:
                status = ResponseStatus.API_ERROR
                metadata["error"] = "crediti_esauriti"
            else:
                status = ResponseStatus.API_ERROR
            metadata["http_status"] = code
        except Exception as e:
            status = ResponseStatus.API_ERROR
            metadata["error"] = str(e)

        elapsed_ms = int((time.monotonic() - start) * 1000)

        return RawPlatformResponse(
            id=str(uuid.uuid4()),
            platform=self.platform_name,
            query_id=query_template.id,
            query_text=query_template.template,
            response_text=response_text,
            status=status,
            timestamp=datetime.now(timezone.utc),
            latency_ms=elapsed_ms,
            model_used=self._model,
            token_count_input=metadata.pop("input_tokens", None),
            token_count_output=metadata.pop("output_tokens", None),
            metadata=metadata,
        )

    async def query_batch(
        self,
        queries: list[QueryTemplate],
        progress_callback: Callable | None = None,
    ) -> list[RawPlatformResponse]:
        results = []
        for qt in queries:
            result = await self.query(qt)
            results.append(result)
            if progress_callback:
                progress_callback(self.platform_name.value, qt.id)
        return results

    async def _call_api_with_retry(
        self, query: str, system_prompt: str | None
    ) -> tuple[str, dict]:
        @retry(
            stop=stop_after_attempt(self._max_retries),
            wait=wait_exponential(multiplier=1, min=2, max=30),
            retry=retry_if_exception_type(
                (httpx.TimeoutException, httpx.HTTPStatusError)
            ),
            reraise=True,
        )
        async def _inner():
            return await self._call_api(query, system_prompt)

        return await _inner()
