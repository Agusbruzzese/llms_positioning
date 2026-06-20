import re


class RankingExtractor:
    """Extrae rankings y posiciones de listas generadas por IA."""

    NUMBERED = [
        re.compile(r"^\s*(\d+)[.)]\s+(.+)$", re.MULTILINE),
        re.compile(r"^\s*\*\*(\d+)[.)]\*\*\s+(.+)$", re.MULTILINE),
        re.compile(r"^\s*#{1,3}\s+(\d+)[.)]\s+(.+)$", re.MULTILINE),
    ]
    BULLETS = [
        re.compile(r"^\s*[-•*]\s+(.+)$", re.MULTILINE),
        re.compile(r"^\s*>\s+(.+)$", re.MULTILINE),
    ]

    def extract_ranking(
        self, text: str, hotel_aliases: list[str]
    ) -> dict:
        norm_text = text.lower()
        norm_aliases = [a.lower() for a in hotel_aliases]

        # Intentar lista numerada
        numbered_items = self._extract_numbered(norm_text)
        if numbered_items:
            for idx, item in enumerate(numbered_items, 1):
                if any(alias in item for alias in norm_aliases):
                    return {
                        "position": idx,
                        "list_total": len(numbered_items),
                        "list_type": "numbered",
                    }
            return {"position": None, "list_total": len(numbered_items), "list_type": "numbered"}

        # Intentar bullets
        bullet_items = self._extract_bullets(norm_text)
        if bullet_items:
            for idx, item in enumerate(bullet_items, 1):
                if any(alias in item for alias in norm_aliases):
                    return {
                        "position": idx,
                        "list_total": len(bullet_items),
                        "list_type": "bullets",
                    }
            return {"position": None, "list_total": len(bullet_items), "list_type": "bullets"}

        # Mención en prosa
        if any(alias in norm_text for alias in norm_aliases):
            return {"position": None, "list_total": None, "list_type": "prose"}

        return {"position": None, "list_total": None, "list_type": "not_found"}

    def share_of_voice(self, text: str, hotel_aliases: list[str]) -> dict:
        """Returns share of voice metrics for the hotel in a list response."""
        norm_text = text.lower()
        norm_aliases = [a.lower() for a in hotel_aliases]
        items = self._extract_numbered(norm_text) or self._extract_bullets(norm_text)
        if not items:
            return {
                "share_of_voice": None,
                "total_hotels_in_list": 0,
                "hotel_list_position": None,
                "is_first_in_list": False,
            }
        hotel_positions = [i for i, item in enumerate(items, 1) if any(a in item for a in norm_aliases)]
        total = len(items)
        return {
            "share_of_voice": round(1 / total, 3) if hotel_positions else 0.0,
            "total_hotels_in_list": total,
            "hotel_list_position": hotel_positions[0] if hotel_positions else None,
            "is_first_in_list": hotel_positions[0] == 1 if hotel_positions else False,
        }

    def extract_all_hotels_in_list(self, text: str) -> list[str]:
        norm_text = text.lower()
        items = self._extract_numbered(norm_text) or self._extract_bullets(norm_text)
        return items

    def _extract_numbered(self, text: str) -> list[str]:
        for pat in self.NUMBERED:
            matches = pat.findall(text)
            if len(matches) >= 2:
                return [m[1] if isinstance(m, tuple) else m for m in matches]
        return []

    def _extract_bullets(self, text: str) -> list[str]:
        for pat in self.BULLETS:
            matches = pat.findall(text)
            if len(matches) >= 2:
                return matches
        return []
