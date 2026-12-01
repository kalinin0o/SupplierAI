from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Request

from app.schemas.health import HealthResponse
from app.schemas.supplier import Category, SupplierSearchResponse
from app.services.supplier import SupplierService
from app.api.supplier_notes import router as notes_router

router = APIRouter(prefix="/api/v1")
router.include_router(notes_router)


@router.get("/health", response_model=HealthResponse, tags=["health"])
async def health() -> HealthResponse:
    """Process liveness only; does not assert database or provider readiness."""
    return HealthResponse()


def get_supplier_service(request: Request) -> SupplierService:
    return request.app.state.supplier_service


@router.get("/suppliers/search", response_model=SupplierSearchResponse, tags=["suppliers"])
async def search_suppliers(category: Category, service: Annotated[SupplierService, Depends(get_supplier_service)],
                           city: Literal["Москва"] = Query(default="Москва")) -> SupplierSearchResponse:
    """2GIS wholesale food store candidates; relevance does not confirm stock or reliability."""
    return await service.search(category)
