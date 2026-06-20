import asyncio

import google.genai as genai
from google.genai import types as genai_types

from src.adapters.base import BaseAdapter
from src.models.response import PlatformName


class GeminiAdapter(BaseAdapter):
    def __init__(
        self,
        api_key: str,
        model: str = "gemini-2.0-flash-lite",
        rate_limit_rpm: int = 4,
        timeout: int = 60,
        **kwargs,
    ) -> None:
        super().__init__(api_key, model, rate_limit_rpm, timeout, **kwargs)
        self._client = genai.Client(api_key=api_key)
        # Il nuovo SDK richiede il prefisso "models/" nel nome del modello
        if not model.startswith("models/"):
            model = f"models/{model}"
        self._model = model

    @property
    def platform_name(self) -> PlatformName:
        return PlatformName.GEMINI

    @staticmethod
    def _is_daily_quota(err_str: str) -> bool:
        daily_markers = [
            "daily", "per day", "per_day", "giornaliera",
            "exceeded your current quota", "quota exceeded",
            "GenerateRequestsPerDay", "FreeTier", "free_tier",
        ]
        return any(m.lower() in err_str.lower() for m in daily_markers)

    async def _call_api(
        self, query: str, system_prompt: str | None
    ) -> tuple[str, dict]:
        import httpx

        config = genai_types.GenerateContentConfig(
            max_output_tokens=1024,
            temperature=0.3,
            system_instruction=system_prompt,
        )

        for attempt in range(4):
            try:
                response = await self._client.aio.models.generate_content(
                    model=self._model,
                    contents=query,
                    config=config,
                )
                break
            except Exception as e:
                err_str = str(e)
                is_rate = "429" in err_str or "quota" in err_str.lower() or "RESOURCE_EXHAUSTED" in err_str
                if is_rate:
                    # Daily quota exhausted — no point retrying until midnight UTC
                    if self._is_daily_quota(err_str):
                        raise httpx.HTTPStatusError(
                            f"Quota giornaliera Gemini esaurita. Riprova dopo le 07:00 UTC. Dettaglio: {err_str}",
                            request=None,
                            response=type("R", (), {"status_code": 429})(),
                        ) from e
                    # RPM throttle — retry with backoff
                    wait = 30 * (attempt + 1)  # 30s, 60s, 90s
                    await asyncio.sleep(wait)
                    if attempt == 3:
                        raise httpx.HTTPStatusError(
                            err_str, request=None,
                            response=type("R", (), {"status_code": 429})()
                        ) from e
                elif "503" in err_str or "Service Unavailable" in err_str:
                    await asyncio.sleep(10 * (attempt + 1))
                    if attempt == 3:
                        raise
                else:
                    raise
        else:
            return "", {"error": "max_retries_exceeded"}

        text = response.text if hasattr(response, "text") else ""
        metadata: dict = {}
        if hasattr(response, "usage_metadata") and response.usage_metadata:
            metadata["input_tokens"] = getattr(response.usage_metadata, "prompt_token_count", None)
            metadata["output_tokens"] = getattr(response.usage_metadata, "candidates_token_count", None)
        return text, metadata
