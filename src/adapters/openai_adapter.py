import openai

from src.adapters.base import BaseAdapter
from src.models.response import PlatformName


class OpenAIAdapter(BaseAdapter):
    def __init__(
        self,
        api_key: str,
        model: str = "gpt-4o-mini",
        rate_limit_rpm: int = 60,
        timeout: int = 45,
        **kwargs,
    ) -> None:
        super().__init__(api_key, model, rate_limit_rpm, timeout, **kwargs)
        self._client = openai.AsyncOpenAI(api_key=api_key, timeout=timeout)

    @property
    def platform_name(self) -> PlatformName:
        return PlatformName.OPENAI

    async def _call_api(
        self, query: str, system_prompt: str | None
    ) -> tuple[str, dict]:
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": query})

        response = await self._client.chat.completions.create(
            model=self._model,
            messages=messages,
            max_tokens=1024,
            temperature=0.3,
        )

        text = response.choices[0].message.content or ""
        metadata = {
            "input_tokens": response.usage.prompt_tokens if response.usage else None,
            "output_tokens": response.usage.completion_tokens if response.usage else None,
            "finish_reason": response.choices[0].finish_reason,
        }
        return text, metadata
