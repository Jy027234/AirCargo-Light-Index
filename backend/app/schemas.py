"""Pydantic schemas for request / response validation."""
from datetime import datetime
from typing import Any
from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Common
# ---------------------------------------------------------------------------
class ApiResponse(BaseModel):
    success: bool = True
    message: str | None = None


# ---------------------------------------------------------------------------
# Ingest
# ---------------------------------------------------------------------------
class IngestTextRequest(BaseModel):
    source_name: str = "manual_input"
    source_type: str = "mixed"
    raw_text: str


class IngestResponse(ApiResponse):
    raw_input_id: int | None = None
    facts_created: int = 0


# ---------------------------------------------------------------------------
# Index
# ---------------------------------------------------------------------------
class IndexItem(BaseModel):
    code: str
    name: str
    scope: str
    route: str | None = None
    value: float
    unit: str | None = None
    explanation: str | None = None


class IndexOverviewResponse(ApiResponse):
    data: list[IndexItem]


class IndexHistoryPoint(BaseModel):
    code: str
    name: str
    value: float
    created_at: datetime


# ---------------------------------------------------------------------------
# Records
# ---------------------------------------------------------------------------
class NormalizedFactItem(BaseModel):
    id: int
    raw_input_id: int | None = None
    fact_type: str
    flight_no: str | None = None
    flight_date: str | None = None
    origin: str | None = None
    dest: str | None = None
    route: str | None = None
    awb_no: str | None = None
    uld_id: str | None = None
    cargo_type: str | None = None
    pieces: int | None = None
    weight_kg: float | None = None
    chargeable_weight: float | None = None
    price_100kg: float | None = None
    price_4t: float | None = None
    price_5t: float | None = None
    created_at: datetime | None = None

    class Config:
        from_attributes = True


class RecordsListResponse(ApiResponse):
    data: list[NormalizedFactItem]
    total: int


class BatchDeleteRequest(BaseModel):
    ids: list[int]


# ---------------------------------------------------------------------------
# Parse Governance
# ---------------------------------------------------------------------------
class ParseJobItem(BaseModel):
    id: int
    raw_input_id: int | None = None
    detected_template: str | None = None
    template_confidence: float | None = None
    status: str
    llm_model_used: str | None = None
    llm_tokens_used: int | None = None
    llm_latency_ms: int | None = None
    validation_passed: bool
    needs_review: bool
    review_reason: str | None = None
    reviewed_by: str | None = None
    reviewed_at: datetime | None = None
    created_at: datetime | None = None

    class Config:
        from_attributes = True


class ParseResultItem(BaseModel):
    id: int
    parse_job_id: int
    raw_input_id: int | None = None
    fact_type: str
    flight_no: str | None = None
    flight_date: str | None = None
    origin: str | None = None
    dest: str | None = None
    route: str | None = None
    awb_no: str | None = None
    uld_id: str | None = None
    position: str | None = None
    cargo_type: str | None = None
    pieces: int | None = None
    weight_kg: float | None = None
    chargeable_weight: float | None = None
    price_100kg: float | None = None
    price_4t: float | None = None
    price_5t: float | None = None
    field_confidence: str | None = None
    overall_confidence: float | None = None
    status: str
    is_imported: bool
    created_at: datetime | None = None

    class Config:
        from_attributes = True


class ReviewQueueItem(BaseModel):
    id: int
    parse_job_id: int
    parse_result_id: int | None = None
    field_name: str
    field_value: str | None = None
    original_value: str | None = None
    confidence: float | None = None
    status: str
    suggested_value: str | None = None
    corrected_value: str | None = None
    review_notes: str | None = None
    reviewed_by: str | None = None
    reviewed_at: datetime | None = None
    created_at: datetime | None = None

    class Config:
        from_attributes = True


class ReviewActionRequest(BaseModel):
    action: str  # confirm, correct, reject
    corrected_value: str | None = None
    review_notes: str | None = None
    reviewed_by: str = "admin"


class ReviewBatchActionRequest(BaseModel):
    item_ids: list[int]
    action: str
    reviewed_by: str = "admin"


class FeedbackSampleItem(BaseModel):
    id: int
    template_code: str
    raw_text_snippet: str
    correct_fields: str
    error_type: str | None = None
    usage_count: int
    quality_score: float
    created_at: datetime | None = None

    class Config:
        from_attributes = True


class ParseJobListResponse(ApiResponse):
    data: list[ParseJobItem]
    total: int


class ParseResultListResponse(ApiResponse):
    data: list[ParseResultItem]
    total: int


class ReviewQueueListResponse(ApiResponse):
    data: list[ReviewQueueItem]
    total: int


class FeedbackSampleListResponse(ApiResponse):
    data: list[FeedbackSampleItem]
    total: int


class GovernanceStatsResponse(ApiResponse):
    total_jobs: int
    pending_review: int
    approved: int
    rejected: int
    avg_confidence: float
    error_types: dict[str, int]


# ---------------------------------------------------------------------------
# Export
# ---------------------------------------------------------------------------
class ExportData(BaseModel):
    product: str
    version: str
    overview: list[IndexItem]
    routes: list[IndexItem]
