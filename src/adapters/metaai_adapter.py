from src.adapters.base import BaseAdapter
from src.models.response import PlatformName, ResponseStatus


class MetaAIAdapter(BaseAdapter):
    """
    Meta AI no tiene API pública oficial.
    El adaptador registra el intento y devuelve estado UNAVAILABLE
    con mensaje explicativo. Nunca bloquea el flujo principal.
    """

    def __init__(
        self,
        api_key: str = "",
        model: str = "meta-ai-web",
        rate_limit_rpm: int = 5,
        timeout: int = 30,
        **kwargs,
    ) -> None:
        super().__init__(api_key, model, rate_limit_rpm, timeout, **kwargs)

    @property
    def platform_name(self) -> PlatformName:
        return PlatformName.METAAI

    async def _call_api(
        self, query: str, system_prompt: str | None
    ) -> tuple[str, dict]:
        metadata = {
            "note": (
                "Meta AI does not have an official public API. "
                "To enable: set META_AI_SCRAPING_ENABLED=true and provide META_AI_COOKIE "
                "in .env with a valid authenticated session cookie from meta.ai."
            ),
            "status_override": ResponseStatus.UNAVAILABLE.value,
        }
        return "", metadata
