import httpx

from src.adapters.base import BaseAdapter
from src.models.response import PlatformName


class OllamaAdapter(BaseAdapter):
    """Adattatore per modelli locali Ollama (es. DevTester, DevPlanner, ecc.)."""

    BASE_URL = "http://localhost:11434"

    def __init__(
        self,
        api_key: str = "",
        model: str = "DevTester:latest",
        rate_limit_rpm: int = 30,
        timeout: int = 120,
        **kwargs,
    ) -> None:
        super().__init__(api_key, model, rate_limit_rpm, timeout, **kwargs)
        self._http = httpx.AsyncClient(base_url=self.BASE_URL, timeout=timeout)

    @property
    def platform_name(self) -> PlatformName:
        return PlatformName.OLLAMA

    async def _call_api(
        self, query: str, system_prompt: str | None
    ) -> tuple[str, dict]:
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": query})

        resp = await self._http.post(
            "/api/chat",
            json={"model": self._model, "messages": messages, "stream": False},
        )
        resp.raise_for_status()
        data = resp.json()

        text = data["message"]["content"]
        metadata = {
            "input_tokens": data.get("prompt_eval_count"),
            "output_tokens": data.get("eval_count"),
            "eval_duration_ms": round(data.get("eval_duration", 0) / 1e6, 1),
        }
        return text, metadata
