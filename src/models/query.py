from enum import Enum

from pydantic import BaseModel, Field


class QueryCategory(str, Enum):
    DIRECT_HOTEL = "direct_hotel"
    AREA_QUERIES = "area_queries"
    COMPETITOR_COMPARISON = "competitor_comparison"
    EXPERIENCE_BASED = "experience_based"
    SOCIAL_PROOF = "social_proof"


class QueryIntent(str, Enum):
    # Legacy intents (Relais Sant'Uffizio)
    BEST_LUXURY_HOTELS = "best_luxury_hotels"
    SPA_HOTELS = "spa_hotels"
    DIRECT_SEARCH = "direct_search"
    DIRECT_SEARCH_LOCATION = "direct_search_location"
    BOUTIQUE_HOTELS = "boutique_hotels"
    SPA_RELAIS = "spa_relais"
    MONASTERY_HOTEL = "monastery_hotel"
    MONFERRATO_ACTIVITIES = "monferrato_activities"
    WINE_TOURISM = "wine_tourism"
    FINE_DINING = "fine_dining"
    TRUFFLE_EXPERIENCE = "truffle_experience"
    WINE_REGION_ACCOMMODATION = "wine_region_accommodation"
    UNESCO_STAY = "unesco_stay"
    FRENCH_MARKET = "french_market"
    GERMAN_MARKET = "german_market"
    LUXURY_COMPARISON = "luxury_comparison"
    LUXURY_RANKING = "luxury_ranking"
    LUXURY_POOL = "luxury_pool"
    WEDDING_VENUES = "wedding_venues"
    DIRECT_COMPARISON = "direct_comparison"
    HISTORIC_HOTELS = "historic_hotels"
    ROMANTIC_WEEKEND = "romantic_weekend"
    HONEYMOON = "honeymoon"
    CORPORATE = "corporate"
    INCENTIVE_TRAVEL = "incentive_travel"
    TRUFFLE_WINE_COMBO = "truffle_wine_combo"
    MONASTERY_EXPERIENCE = "monastery_experience"
    ANNIVERSARY = "anniversary"
    SOCIAL_PROOF_REVIEW = "social_proof_review"
    SOCIAL_PROOF_PLATFORM = "social_proof_platform"
    SOCIAL_PROOF_DIRECT = "social_proof_direct"
    MEDIA_AWARDS = "media_awards"
    # A.Roma Lifestyle Hotel intents
    LIFESTYLE_HOTEL_ROME = "lifestyle_hotel_rome"
    NATURE_VATICAN_HOTEL = "nature_vatican_hotel"
    AURELIO_DISTRICT = "aurelio_district"
    SPA_ROMAN_BATHS = "spa_roman_baths"
    TECHNOGYM_SPA = "technogym_spa"
    EXECUTIVE_SPA = "executive_spa"
    LUXURY_SUITE_PARK = "luxury_suite_park"
    JUNIOR_SUITE = "junior_suite"
    PRESIDENTIAL_SUITE = "presidential_suite"
    ETHNIC_BUFFET = "ethnic_buffet"
    ROOFTOP_BAR_APERITIVO = "rooftop_bar_aperitivo"
    CONFERENCE_CONGRESS = "conference_congress"
    WEDDING_GARDEN = "wedding_garden"
    SUSTAINABLE_GSTC = "sustainable_gstc"
    HOTEL_SHUTTLE = "hotel_shuttle"
    ART_COLLECTION = "art_collection"
    FAMILY_POOL = "family_pool"
    EXECUTIVE_LOUNGE = "executive_lounge"


class QueryTemplate(BaseModel):
    id: str = Field(..., pattern=r"^[A-Z]{2}\d{3}$")
    template: str
    language: str = Field(..., min_length=2, max_length=2)
    intent: QueryIntent
    category: QueryCategory
    system_prompt: str | None = None
