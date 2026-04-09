import enum
from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    JSON,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import DeclarativeBase, relationship
from uuid_extensions import uuid7


class Base(DeclarativeBase):
    pass


def new_uuid7():
    return uuid7()


class ExtractionType(str, enum.Enum):
    text = "text"
    model = "model"


class File(Base):
    __tablename__ = "files"

    id = Column(UUID(as_uuid=True), primary_key=True, default=new_uuid7)
    name = Column(String, nullable=False, index=True)
    data = Column(LargeBinary, nullable=False)
    hash = Column(String, nullable=False, unique=True, index=True)
    # "metadata" is reserved in SQLAlchemy's MetaData; use file_metadata as Python attr
    file_metadata = Column("metadata", JSON, nullable=True)
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        index=True,
        default=lambda: datetime.now(timezone.utc),
    )

    content = relationship("FileContent", back_populates="file", uselist=False)


class TargetSchema(Base):
    __tablename__ = "target_schemas"

    id = Column(UUID(as_uuid=True), primary_key=True, default=new_uuid7)
    schema = Column(JSON, nullable=False)
    # SHA-256 of canonicalized (sorted-keys) JSON — used for deduplication
    schema_hash = Column(String, nullable=False, unique=True, index=True)
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        index=True,
        default=lambda: datetime.now(timezone.utc),
    )


class FileContent(Base):
    __tablename__ = "file_contents"

    id = Column(UUID(as_uuid=True), primary_key=True, default=new_uuid7)
    file_id = Column(
        UUID(as_uuid=True), ForeignKey("files.id"), nullable=False,
        unique=True, index=True
    )
    content = Column(Text, nullable=False)
    extraction_type = Column(
        Enum(ExtractionType, name="extraction_type_enum"), nullable=False
    )
    extraction_model = Column(String, nullable=True)
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        index=True,
        default=lambda: datetime.now(timezone.utc),
    )

    file = relationship("File", back_populates="content")
    structured_data = relationship("StructuredData", back_populates="file_content")


class StructuredData(Base):
    __tablename__ = "structured_data"

    id = Column(UUID(as_uuid=True), primary_key=True, default=new_uuid7)
    file_content_id = Column(
        UUID(as_uuid=True), ForeignKey("file_contents.id"), nullable=False, index=True
    )
    target_schema_id = Column(
        UUID(as_uuid=True), ForeignKey("target_schemas.id"), nullable=False, index=True
    )
    # Python attr name differs from DB column name to avoid shadowing the class name
    output = Column("structured_data", JSON, nullable=False)
    extraction_model = Column(String, nullable=False)
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        index=True,
        default=lambda: datetime.now(timezone.utc),
    )

    __table_args__ = (
        UniqueConstraint(
            "file_content_id",
            "target_schema_id",
            name="uq_structured_data_content_schema",
        ),
    )

    file_content = relationship("FileContent", back_populates="structured_data")
    target_schema = relationship("TargetSchema")
