"""add referral payment tracking fields

Revision ID: 20260215_0010
Revises: 20260214_0009
Create Date: 2026-02-15 13:30:00.000000
"""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "20260215_0010"
down_revision = "20260214_0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("referrals", sa.Column("referral_price_inr", sa.Float(), nullable=True))
    op.add_column(
        "referrals",
        sa.Column("payment_status", sa.String(length=30), nullable=False, server_default="pending"),
    )
    op.add_column(
        "referrals",
        sa.Column("payment_method", sa.String(length=30), nullable=False, server_default="upi"),
    )
    op.add_column("referrals", sa.Column("upi_id", sa.String(length=255), nullable=True))
    op.add_column("referrals", sa.Column("payment_reference", sa.String(length=255), nullable=True))
    op.add_column("referrals", sa.Column("paid_at", sa.DateTime(timezone=True), nullable=True))

    op.create_index("ix_referrals_payment_status", "referrals", ["payment_status"], unique=False)
    op.create_index("ix_referrals_payment_method", "referrals", ["payment_method"], unique=False)
    op.create_index("ix_referrals_paid_at", "referrals", ["paid_at"], unique=False)

    op.alter_column("referrals", "payment_status", server_default=None)
    op.alter_column("referrals", "payment_method", server_default=None)


def downgrade() -> None:
    op.drop_index("ix_referrals_paid_at", table_name="referrals")
    op.drop_index("ix_referrals_payment_method", table_name="referrals")
    op.drop_index("ix_referrals_payment_status", table_name="referrals")

    op.drop_column("referrals", "paid_at")
    op.drop_column("referrals", "payment_reference")
    op.drop_column("referrals", "upi_id")
    op.drop_column("referrals", "payment_method")
    op.drop_column("referrals", "payment_status")
    op.drop_column("referrals", "referral_price_inr")

