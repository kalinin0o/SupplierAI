from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class SupplierNotesInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    minimum_order: str | None = Field(default=None, max_length=500)
    approximate_price: str | None = Field(default=None, max_length=500)
    certificates: str | None = Field(default=None, max_length=2000)
    delivery_terms: str | None = Field(default=None, max_length=2000)
    service_region: str | None = Field(default=None, max_length=500)
    comment: str | None = Field(default=None, max_length=5000)

    @field_validator("*", mode="before")
    @classmethod
    def normalize_empty_text(cls, value):
        if isinstance(value, str):
            if "\x00" in value:
                raise ValueError("NUL is not allowed in text")
            return value.strip() or None
        return value


class SupplierNotesOut(SupplierNotesInput):
    model_config = ConfigDict(from_attributes=True, extra="forbid")

    id: UUID | None = None
    supplier_id: str
    created_at: datetime | None = None
    updated_at: datetime | None = None
