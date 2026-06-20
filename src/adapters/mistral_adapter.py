from mistralai.client import Mistral
from mistralai.client.models import SystemMessage, UserMessage

from src.adapters.base import BaseAdapter
from src.models.response import PlatformName


class MistralAdapter(BaseAdapter):
    def __init__(
        self,
        api_key: str,
        model: str = "mistral-small-latest",
        rate_limit_rpm: int = 60,
        timeout: int = 45,
        **kwargs,
    ) -> None:
        super().__init__(api_key, model, rate_limit_rpm, timeout, **kwargs)
        self._client = Mistral(api_key=api_key, timeout_ms=timeout * 1000)

    @property
    def platform_name(self) -> PlatformName:
        return PlatformName.MISTRAL

    async def _call_api(
        self, query: str, system_prompt: str | None
    ) -> tuple[str, dict]:
        messages = []
        if system_prompt:
            messages.append(SystemMessage(content=system_prompt))
        messages.append(UserMessage(content=query))

        response = await self._client.chat.complete_async(
            model=self._model,
            messages=messages,
            max_tokens=1024,
            temperature=0.3,
        )

        text = response.choices[0].message.content or ""
        metadata: dict = {}
        if response.usage:
            metadata["input_tokens"] = response.usage.prompt_tokens
            metadata["output_tokens"] = response.usage.completion_tokens
        return text, metadata
