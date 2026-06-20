import httpx

from src.adapters.base import BaseAdapter
from src.models.response import PlatformName


class PerplexityAdapter(BaseAdapter):
    """Usa la API de Perplexity, compatible con el formato OpenAI."""

    BASE_URL = "https://api.perplexity.ai"

    def __init__(
        self,
        api_key: str,
        model: str = "llama-3.1-sonar-small-128k-online",
        rate_limit_rpm: int = 20,
        timeout: int = 60,
        **kwargs,
    ) -> None:
        super().__init__(api_key, model, rate_limit_rpm, timeout, **kwargs)
        self._client = httpx.AsyncClient(
            base_url=self.BASE_URL,
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=timeout,
        )

    @property
    def platform_name(self) -> PlatformName:
        return PlatformName.PERPLEXITY

    async def _call_api(
        self, query: str, system_prompt: str | None
    ) -> tuple[str, dict]:
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": query})

        resp = await self._client.post(
            "/chat/completions",
            json={"model": self._model, "messages": messages, "max_tokens": 1024},
        )
        resp.raise_for_status()
        data = resp.json()

        text = data["choices"][0]["message"]["content"]
        metadata: dict = {}
        if "usage" in data:
            metadata["input_tokens"] = data["usage"].get("prompt_tokens")
            metadata["output_tokens"] = data["usage"].get("completion_tokens")
        if "citations" in data:
            metadata["citations"] = data["citations"]
        return text, metadata
