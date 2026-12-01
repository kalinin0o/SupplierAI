"""User-entered cooperation terms, linked only by external 2GIS branch ID."""
from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "supplier_notes",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("supplier_id", sa.String(128), nullable=False),
        sa.Column("minimum_order", sa.Text(), nullable=True),
        sa.Column("approximate_price", sa.Text(), nullable=True),
        sa.Column("certificates", sa.Text(), nullable=True),
        sa.Column("delivery_terms", sa.Text(), nullable=True),
        sa.Column("service_region", sa.Text(), nullable=True),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("supplier_id", name="uq_supplier_notes_supplier_id"),
    )


def downgrade() -> None:
    op.drop_table("supplier_notes")
