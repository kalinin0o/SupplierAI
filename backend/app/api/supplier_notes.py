from typing import Annotated

from fastapi import APIRouter, Depends, Path, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_session
from app.db.supplier_notes import get_note, put_note
from app.schemas.supplier_notes import SupplierNotesInput, SupplierNotesOut

router = APIRouter(tags=["supplier notes"])
Session = Annotated[AsyncSession, Depends(get_session)]
SupplierId = Annotated[str, Path(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9_-]+$")]


@router.get("/suppliers/{supplier_id}/notes", response_model=SupplierNotesOut)
async def read_notes(supplier_id: SupplierId, session: Session, response: Response) -> SupplierNotesOut:
    response.headers["Cache-Control"] = "no-store"
    note = await get_note(session, supplier_id)
    return SupplierNotesOut.model_validate(note) if note is not None else SupplierNotesOut(supplier_id=supplier_id)


@router.put("/suppliers/{supplier_id}/notes", response_model=SupplierNotesOut)
async def write_notes(supplier_id: SupplierId, payload: SupplierNotesInput, session: Session, response: Response) -> SupplierNotesOut:
    response.headers["Cache-Control"] = "no-store"
    async with session.begin():
        note = await put_note(session, supplier_id, payload.model_dump())
        result = SupplierNotesOut.model_validate(note)
    return result
