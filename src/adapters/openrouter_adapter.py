import openai

from src.adapters.base import BaseAdapter
from src.models.response import PlatformName


class OpenRouterAdapter(BaseAdapter):
    BASE_URL = "https://openrouter.ai/api/v1"

    def __init__(
        self,
        api_key: str,
        model: str = "openai/gpt-4o-mini",
        rate_limit_rpm: int = 30,
        timeout: int = 45,
        platform_name_override: PlatformName | None = None,
        **kwargs,
    ) -> None:
        super().__init__(api_key, model, rate_limit_rpm, timeout, **kwargs)
        self._platform_name_override = platform_name_override
        self._client = openai.AsyncOpenAI(
            api_key=api_key,
            base_url=self.BASE_URL,
            timeout=timeout,
            default_headers={
                "HTTP-Referer": "https://github.com/hotel-ai-analyzer",
                "X-Title": "Hotel AI Positioning Analyzer",
            },
        )

    @property
    def platform_name(self) -> PlatformName:
        return self._platform_name_override or PlatformName.OPENROUTER

    async def _call_api(
        self, query: str, system_prompt: str | None
    ) -> tuple[str, dict]:
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": query})

        try:
            response = await self._client.chat.completions.create(
                model=self._model,
                messages=messages,
                max_tokens=1024,
                temperature=0.3,
            )
        except Exception as e:
            err = str(e)
            if "402" in err or "Payment Required" in err or "insufficient" in err.lower():
                import httpx
                raise httpx.HTTPStatusError(
                    f"Crediti OpenRouter esauriti per il modello {self._model}. "
                    "Ricaricare su openrouter.ai/settings/credits",
                    request=None,
                    response=type("R", (), {"status_code": 402})(),
                ) from e
            raise

        text = response.choices[0].message.content or ""
        metadata = {
            "input_tokens": response.usage.prompt_tokens if response.usage else None,
            "output_tokens": response.usage.completion_tokens if response.usage else None,
            "finish_reason": response.choices[0].finish_reason,
            "model_used": response.model,
        }
        return text, metadata
