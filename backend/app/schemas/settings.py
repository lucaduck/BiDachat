from pydantic import BaseModel


class SystemSettingsResponse(BaseModel):
    gemini_configured: bool
    openai_configured: bool
    openrouter_configured: bool
    vertex_configured: bool
    external_ai_gateway_providers: list[str]
    embedding_provider: str
    embedding_model: str
    embedding_dimensions: int
    vision_provider: str
    vision_model: str
    document_max_size_bytes: int
    jwt_access_ttl_minutes: int
    jwt_refresh_ttl_minutes: int
    widget_allowed_origins: list[str]
