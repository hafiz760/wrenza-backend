"""Add bundle offers and the order columns that record which one applied.

Revision ID: b4e7a1c9d203
Revises: 6c2d9f41a8b7
"""
from alembic import op
import sqlalchemy as sa

revision = "b4e7a1c9d203"
down_revision = "6c2d9f41a8b7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "bundle_offers",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("slug", sa.String(120), nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("image_url", sa.String(500), nullable=True),
        sa.Column("tiers", sa.JSON(), nullable=False),
        sa.Column("category_ids", sa.JSON(), nullable=False),
        sa.Column("product_ids", sa.JSON(), nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("meta_title", sa.String(255), nullable=True),
        sa.Column("meta_description", sa.String(500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_bundle_offers_slug", "bundle_offers", ["slug"], unique=True)

    op.add_column(
        "orders",
        sa.Column(
            "bundle_offer_id",
            sa.UUID(),
            sa.ForeignKey("bundle_offers.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.add_column("orders", sa.Column("bundle_snapshot", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("orders", "bundle_snapshot")
    op.drop_column("orders", "bundle_offer_id")
    op.drop_index("ix_bundle_offers_slug", table_name="bundle_offers")
    op.drop_table("bundle_offers")
