from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.supplier_note import SupplierNote


async def get_note(session: AsyncSession, supplier_id: str) -> SupplierNote | None:
    return await session.scalar(select(SupplierNote).where(SupplierNote.supplier_id == supplier_id))


async def put_note(session: AsyncSession, supplier_id: str, values: dict[str, str | None]) -> SupplierNote:
    # Atomic upsert: simultaneous creates cannot violate the unique branch identifier.
    statement = insert(SupplierNote).values(supplier_id=supplier_id, **values)
    statement = statement.on_conflict_do_update(
        index_elements=[SupplierNote.supplier_id],
        set_={**values, "updated_at": func.clock_timestamp()},
    ).returning(SupplierNote).execution_options(populate_existing=True)
    return (await session.scalars(statement)).one()
