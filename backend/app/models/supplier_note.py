from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class SupplierNote(Base):
    __tablename__ = "supplier_notes"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    # External branch identifier only: no copy of the 2GIS catalogue and no catalogue FK.
    supplier_id: Mapped[str] = mapped_column(String(128), unique=True)
    minimum_order: Mapped[str | None] = mapped_column(Text, nullable=True)
    approximate_price: Mapped[str | None] = mapped_column(Text, nullable=True)
    certificates: Mapped[str | None] = mapped_column(Text, nullable=True)
    delivery_terms: Mapped[str | None] = mapped_column(Text, nullable=True)
    service_region: Mapped[str | None] = mapped_column(Text, nullable=True)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
