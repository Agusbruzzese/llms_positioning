import httpx

from src.adapters.base import BaseAdapter
from src.models.response import PlatformName, ResponseStatus


class CopilotAdapter(BaseAdapter):
    """
    Estrategia dual para Microsoft Copilot:
    - Modo 'bing_search_api': usa Bing Search API v7 y formatea snippets.
      Nota: no es un LLM real; los resultados reflejan el índice de búsqueda,
      no una respuesta conversacional. Se documenta en el reporte.
    - Modo 'scraping': requiere cookies de sesión de copilot.microsoft.com.
    """

    BING_ENDPOINT = "https://api.bing.microsoft.com/v7.0/search"

    def __init__(
        self,
        api_key: str,
        model: str = "bing-search-v7",
        rate_limit_rpm: int = 10,
        timeout: int = 30,
        mode: str = "bing_search_api",
        **kwargs,
    ) -> None:
        super().__init__(api_key, model, rate_limit_rpm, timeout, **kwargs)
        self._mode = mode

    @property
    def platform_name(self) -> PlatformName:
        return PlatformName.COPILOT

    async def _call_api(
        self, query: str, system_prompt: str | None
    ) -> tuple[str, dict]:
        if self._mode == "bing_search_api":
            return await self._call_bing_api(query)
        return self._scraping_unavailable()

    async def _call_bing_api(self, query: str) -> tuple[str, dict]:
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            resp = await client.get(
                self.BING_ENDPOINT,
                params={"q": query, "count": 10, "mkt": "it-IT"},
                headers={"Ocp-Apim-Subscription-Key": self._api_key},
            )
            resp.raise_for_status()
            data = resp.json()

        snippets = []
        for item in data.get("webPages", {}).get("value", []):
            name = item.get("name", "")
            snippet = item.get("snippet", "")
            snippets.append(f"- {name}: {snippet}")

        composed = "\n".join(snippets) if snippets else ""
        metadata = {
            "source": "bing_search_api",
            "result_count": len(snippets),
            "note": "Bing Search results, not a conversational LLM response",
        }
        return composed, metadata

    def _scraping_unavailable(self) -> tuple[str, dict]:
        return "", {
            "source": "scraping",
            "note": "Copilot scraping requires manual session cookies configuration",
            "status_override": ResponseStatus.SCRAPING_FAILED.value,
        }
