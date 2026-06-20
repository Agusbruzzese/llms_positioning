from pathlib import Path

import yaml
from pydantic import ValidationError

from src.models.query import QueryCategory, QueryIntent, QueryTemplate
from src.models.report import Competitor


class ConfigLoader:
    def __init__(
        self,
        settings_path: str = "./config/settings.yaml",
        queries_path: str = "./config/queries.yaml",
        competitors_path: str = "./config/competitors.yaml",
    ) -> None:
        self._settings_path = Path(settings_path)
        self._queries_path = Path(queries_path)
        self._competitors_path = Path(competitors_path)

    def _load_yaml(self, path: Path) -> dict:
        with path.open(encoding="utf-8") as f:
            return yaml.safe_load(f)

    def load_settings(self) -> dict:
        return self._load_yaml(self._settings_path)

    def load_queries(self) -> list[QueryTemplate]:
        raw = self._load_yaml(self._queries_path)
        queries: list[QueryTemplate] = []
        for category_key, items in raw.get("queries", {}).items():
            category = QueryCategory(category_key)
            for item in items:
                queries.append(
                    QueryTemplate(
                        id=item["id"],
                        template=item["template"],
                        language=item["language"],
                        intent=QueryIntent(item["intent"]),
                        category=category,
                    )
                )
        return queries

    def load_competitors(self) -> list[Competitor]:
        raw = self._load_yaml(self._competitors_path)
        competitors: list[Competitor] = []
        for item in raw.get("competitors", []):
            competitors.append(
                Competitor(
                    id=item["id"],
                    name=item["name"],
                    location=item["location"],
                    category=item["category"],
                    aliases=item.get("aliases", []),
                )
            )
        return competitors

    def validate_all(self) -> bool:
        try:
            self.load_settings()
            self.load_queries()
            self.load_competitors()
            return True
        except (yaml.YAMLError, ValidationError, KeyError) as e:
            raise ValueError(f"Config validation failed: {e}") from e
