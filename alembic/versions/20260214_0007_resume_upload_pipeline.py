"""Resume upload pipeline columns and status tracking

Revision ID: 20260214_0007
Revises: 20260213_0006
Create Date: 2026-02-14 19:45:00.000000
"""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "20260214_0007"
down_revision = "20260213_0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("resumes") as batch_op:
        batch_op.alter_column(
            "file_url",
            new_column_name="file_name",
            existing_type=sa.String(length=500),
        )
        batch_op.alter_column(
            "raw_text",
            new_column_name="resume_text",
            existing_type=sa.Text(),
        )
        batch_op.add_column(sa.Column("uploaded_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("processing_status", sa.String(length=20), nullable=True))
        batch_op.add_column(sa.Column("processing_error", sa.Text(), nullable=True))

    op.execute(
        """
        UPDATE resumes
        SET uploaded_at = COALESCE(created_at, NOW())
        WHERE uploaded_at IS NULL
        """
    )
    op.execute(
        """
        UPDATE resumes
        SET processing_status = CASE
            WHEN resume_embedding IS NULL THEN 'processing'
            ELSE 'completed'
        END
        WHERE processing_status IS NULL
        """
    )

    with op.batch_alter_table("resumes") as batch_op:
        batch_op.alter_column("uploaded_at", nullable=False)
        batch_op.alter_column("processing_status", nullable=False)

    op.create_index("ix_resumes_uploaded_at", "resumes", ["uploaded_at"], unique=False)
    op.create_index(
        "ix_resumes_processing_status",
        "resumes",
        ["processing_status"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_resumes_processing_status", table_name="resumes")
    op.drop_index("ix_resumes_uploaded_at", table_name="resumes")

    with op.batch_alter_table("resumes") as batch_op:
        batch_op.drop_column("processing_error")
        batch_op.drop_column("processing_status")
        batch_op.drop_column("uploaded_at")
        batch_op.alter_column(
            "resume_text",
            new_column_name="raw_text",
            existing_type=sa.Text(),
        )
        batch_op.alter_column(
            "file_name",
            new_column_name="file_url",
            existing_type=sa.String(length=500),
        )
