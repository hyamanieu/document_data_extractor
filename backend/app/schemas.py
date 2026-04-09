from typing import Any, Literal

from pydantic import BaseModel


class FileUploadResponse(BaseModel):
    file_id: str


class SchemaCreateRequest(BaseModel):
    schema: dict[str, Literal["string", "list"]]


class SchemaCreateResponse(BaseModel):
    schema_id: str


class FileContentResponse(BaseModel):
    file_content_id: str
    extraction_type: str
    extraction_model: str | None = None


class ExtractStructuredRequest(BaseModel):
    file_content_id: str
    schema_id: str


class StructuredDataResponse(BaseModel):
    structured_data: dict[str, Any]


class ProcessResponse(BaseModel):
    file_id: str
    schema_id: str
    file_content_id: str
    structured_data: dict[str, Any]
