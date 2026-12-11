"""Add bank deposit payment settings.

Revision ID: c8f2d5a7e914
Revises: b4e7a1c9d203
"""
from alembic import op
import sqlalchemy as sa

revision = "c8f2d5a7e914"
down_revision = "b4e7a1c9d203"
branch_labels = None
depends_on = None

_TEXT_COLUMNS = [
    ("bank_name", sa.String(100)),
    ("bank_account_title", sa.String(150)),
    ("bank_account_number", sa.String(50)),
    ("bank_iban", sa.String(50)),
    ("bank_branch", sa.String(150)),
    ("bank_qr_url", sa.String(500)),
    ("bank_instructions", sa.Text()),
    ("bank_proof_whatsapp", sa.String(20)),
    ("bank_proof_email", sa.String(255)),
]


def upgrade() -> None:
    op.add_column(
        "store_settings",
        sa.Column(
            "bank_transfer_enabled",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    for name, column_type in _TEXT_COLUMNS:
        op.add_column("store_settings", sa.Column(name, column_type, nullable=True))


def downgrade() -> None:
    for name, _ in reversed(_TEXT_COLUMNS):
        op.drop_column("store_settings", name)
    op.drop_column("store_settings", "bank_transfer_enabled")
