from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field


class Category(StrEnum):
    meat = "meat"
    dairy = "dairy"
    produce = "produce"
    grocery = "grocery"


class SupplierOut(BaseModel):
    source_id: str
    name: str
    category: Category
    city: Literal["Москва"] = "Москва"
    phone: str | None = None
    website: str | None = None
    address: str | None = None
    source_url: str
    relevance_score: int = Field(ge=0, le=100)
    relevance_reasons: list[str]
    category_match: Literal["rubric", "name", "unconfirmed"]
    source_categories: list[str] = Field(default_factory=list)
    store_type: str | None = None
    price: str | None = None
    min_order_quantity: str | None = None
    certificates: str | None = None
    delivery: str | None = None


class SupplierSearchResponse(BaseModel):
    suppliers: list[SupplierOut]
    total: int
    truncated: bool = False
    warnings: list[str] = Field(default_factory=list)
