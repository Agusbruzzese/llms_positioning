import anthropic

from src.adapters.base import BaseAdapter
from src.models.response import PlatformName


class AnthropicAdapter(BaseAdapter):
    def __init__(
        self,
        api_key: str,
        model: str = "claude-haiku-4-5-20251001",
        rate_limit_rpm: int = 50,
        timeout: int = 45,
        **kwargs,
    ) -> None:
        super().__init__(api_key, model, rate_limit_rpm, timeout, **kwargs)
        self._client = anthropic.AsyncAnthropic(api_key=api_key, timeout=timeout)

    @property
    def platform_name(self) -> PlatformName:
        return PlatformName.ANTHROPIC

    async def _call_api(
        self, query: str, system_prompt: str | None
    ) -> tuple[str, dict]:
        kwargs: dict = {
            "model": self._model,
            "max_tokens": 1024,
            "messages": [{"role": "user", "content": query}],
        }
        if system_prompt:
            kwargs["system"] = system_prompt

        response = await self._client.messages.create(**kwargs)

        text = response.content[0].text if response.content else ""
        metadata = {
            "input_tokens": response.usage.input_tokens,
            "output_tokens": response.usage.output_tokens,
            "stop_reason": response.stop_reason,
        }
        return text, metadata
