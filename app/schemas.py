import re
from typing import List, Optional
from pydantic import BaseModel, Field, field_validator


class ChatRequest(BaseModel):
    model_config = {"extra": "forbid"}

    session_id: str = Field(
        ...,
        min_length=1,
        max_length=64,
        description="Unique identifier for the user session"
    )
    message: str = Field(
        ...,
        min_length=1,
        max_length=1000,
        description="User message (max 1000 characters as per Security Guide)"
    )

    @field_validator("message")
    @classmethod
    def clean_message(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Message cannot be empty or purely whitespace.")
        return cleaned


class Citation(BaseModel):
    model_config = {"extra": "forbid"}

    doc_title: str
    section: str
    page: Optional[int] = None
    excerpt: str
    url: Optional[str] = None


class ChatResponse(BaseModel):
    model_config = {"extra": "forbid"}

    answer: str
    citations: List[Citation] = Field(default_factory=list)
    tools_used: List[str] = Field(default_factory=list)
    latency_ms: int
    route: Optional[str] = None


class HealthResponse(BaseModel):
    status: str
    db_connected: bool
    index_loaded: bool
    llm_provider: str
    version: str = "1.0.0"


class ExampleQuestionsResponse(BaseModel):
    examples: List[str]


# Database models
class ItemModel(BaseModel):
    sku: str
    name: str
    aliases: List[str] = Field(default_factory=list)
    category: str
    hsn_code: str
    gst_rate: float
    unit_price: float
    quantity: int
    reorder_level: int
    supplier_id: str
    updated_at: Optional[str] = None


class SupplierModel(BaseModel):
    supplier_id: str
    name: str
    gstin: str
    state: str
