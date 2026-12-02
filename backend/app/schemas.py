"""Pydantic request models for the ZEIN API."""

from __future__ import annotations

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    email: str
    password: str


class SourceCreate(BaseModel):
    id: str | None = None
    name: str
    provider: str | None = None
    organization_code: str | None = None
    source_type: str = "institutional"
    contact: str | None = None
    classification: str = "internal"
    notes: str | None = None
    is_synthetic: bool = False


class DatasetCreate(BaseModel):
    id: str | None = None
    name: str
    description: str = ""
    source_id: str
    domain: str = "farmchain"
    schema_type: str
    indicator_codes: list[str] = Field(default_factory=list)
    classification: str = "internal"
    refresh_cadence: str = "monthly"
    cadence_days: int = 30
    is_synthetic: bool = False
    disclaimer: str | None = None


class ForecastJobRequest(BaseModel):
    target_code: str = Field(description="PRODUCTION_TONNES or MARKET_PRICE")
    commodity_id: str = "MAIZE"
    geography_id: str | None = None
    horizon_months: int = 6
    model_version_id: str | None = None


class IngestionResponse(BaseModel):
    id: str
    status: str
    dataset_id: str
    rows_received: int
    rows_accepted: int
    rows_rejected: int
    rows_duplicate: int
    observations_accepted: int
    warnings: int
    errors: int
