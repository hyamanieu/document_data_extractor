"""initial schema

Revision ID: 001
Revises:
Create Date: 2026-04-09

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision: str = "001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ENUM type
    op.execute("CREATE TYPE extraction_type_enum AS ENUM ('text', 'model')")

    op.create_table(
        "files",
        sa.Column("id", UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("data", sa.LargeBinary(), nullable=False),
        sa.Column("hash", sa.String(), nullable=False),
        sa.Column("metadata", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_files_name", "files", ["name"])
    op.create_index("ix_files_hash", "files", ["hash"], unique=True)
    op.create_index("ix_files_created_at", "files", ["created_at"])

    op.create_table(
        "target_schemas",
        sa.Column("id", UUID(as_uuid=True), nullable=False),
        sa.Column("schema", sa.JSON(), nullable=False),
        sa.Column("schema_hash", sa.String(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_target_schemas_schema_hash", "target_schemas", ["schema_hash"], unique=True
    )
    op.create_index("ix_target_schemas_created_at", "target_schemas", ["created_at"])

    op.create_table(
        "file_contents",
        sa.Column("id", UUID(as_uuid=True), nullable=False),
        sa.Column("file_id", UUID(as_uuid=True), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column(
            "extraction_type",
            sa.Enum("text", "model", name="extraction_type_enum", create_type=False),
            nullable=False,
        ),
        sa.Column("extraction_model", sa.String(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["file_id"], ["files.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_file_contents_file_id", "file_contents", ["file_id"], unique=True
    )
    op.create_index("ix_file_contents_created_at", "file_contents", ["created_at"])

    op.create_table(
        "structured_data",
        sa.Column("id", UUID(as_uuid=True), nullable=False),
        sa.Column("file_content_id", UUID(as_uuid=True), nullable=False),
        sa.Column("target_schema_id", UUID(as_uuid=True), nullable=False),
        sa.Column("structured_data", sa.JSON(), nullable=False),
        sa.Column("extraction_model", sa.String(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["file_content_id"], ["file_contents.id"]),
        sa.ForeignKeyConstraint(["target_schema_id"], ["target_schemas.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "file_content_id",
            "target_schema_id",
            name="uq_structured_data_content_schema",
        ),
    )
    op.create_index(
        "ix_structured_data_file_content_id",
        "structured_data",
        ["file_content_id"],
    )
    op.create_index(
        "ix_structured_data_target_schema_id",
        "structured_data",
        ["target_schema_id"],
    )
    op.create_index(
        "ix_structured_data_created_at", "structured_data", ["created_at"]
    )


def downgrade() -> None:
    op.drop_table("structured_data")
    op.drop_table("file_contents")
    op.drop_table("target_schemas")
    op.drop_table("files")
    op.execute("DROP TYPE extraction_type_enum")
