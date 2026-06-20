from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field

from src.models.query import QueryCategory


class PlatformName(str, Enum):
    # Direct adapters (legacy)
    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    GEMINI = "gemini"
    COPILOT = "copilot"
    PERPLEXITY = "perplexity"
    METAAI = "metaai"
    MISTRAL = "mistral"
    OLLAMA = "ollama"
    OPENROUTER = "openrouter"
    # OpenRouter-backed platforms
    CHATGPT = "chatgpt"
    CLAUDE_AI = "claude_ai"
    GEMINI_AI = "gemini_ai"
    META_AI = "meta_ai"
    MISTRAL_AI = "mistral_ai"
    DEEPSEEK = "deepseek"
    PERPLEXITY_AI = "perplexity_ai"
    COHERE = "cohere"
    QWEN = "qwen"
    GROK = "grok"
    PHI = "phi"
    NOUS_HERMES = "nous_hermes"
    NVIDIA_NEMOTRON = "nvidia_nemotron"
    AMAZON_NOVA = "amazon_nova"
    YI_LARGE = "yi_large"
    GEMMA = "gemma"
    LLAMA_VISION = "llama_vision"


class ResponseStatus(str, Enum):
    SUCCESS = "success"
    RATE_LIMITED = "rate_limited"
    API_ERROR = "api_error"
    TIMEOUT = "timeout"
    SCRAPING_FAILED = "scraping_failed"
    UNAVAILABLE = "unavailable"
    INVALID_RESPONSE = "invalid_response"


class RawPlatformResponse(BaseModel):
    id: str
    platform: PlatformName
    query_id: str
    query_text: str
    response_text: str
    status: ResponseStatus
    timestamp: datetime
    latency_ms: int
    model_used: str
    token_count_input: int | None = None
    token_count_output: int | None = None
    metadata: dict = Field(default_factory=dict)


class NormalizedResponse(BaseModel):
    raw_response_id: str
    platform: PlatformName
    query_id: str
    query_category: QueryCategory
    hotel_mentioned: bool
    hotel_mention_count: int
    mention_positions: list[int]
    extracted_hotel_names: list[str]
    competitor_mentions: list[str]
    area_keywords_found: list[str]
    language_detected: str
    word_count: int
    timestamp: datetime
    cited_urls: list[str] = Field(default_factory=list)
