"""Core pipeline: file storage, text extraction, structured data extraction."""

import base64
import hashlib
import io
import json
import os
from pathlib import Path
from uuid import UUID

import litellm
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app import models

TEXT_EXTRACTION_THRESHOLD = int(os.getenv("TEXT_EXTRACTION_THRESHOLD", "100"))
VISION_MODEL = os.getenv("VISION_MODEL", "anthropic/claude-opus-4-5")
LLM_MODEL = os.getenv("LLM_MODEL", "anthropic/claude-haiku-4-5-20251001")


# ---------------------------------------------------------------------------
# Step 1 – store file (hash-deduplicated)
# ---------------------------------------------------------------------------

def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


async def store_file(
    db: AsyncSession,
    name: str,
    data: bytes,
    content_type: str | None = None,
) -> UUID:
    file_hash = _sha256(data)
    result = await db.execute(select(models.File).where(models.File.hash == file_hash))
    existing = result.scalar_one_or_none()
    if existing:
        return existing.id

    file_obj = models.File(
        name=name,
        data=data,
        hash=file_hash,
        file_metadata={"content_type": content_type} if content_type else {},
    )
    db.add(file_obj)
    await db.commit()
    await db.refresh(file_obj)
    return file_obj.id


# ---------------------------------------------------------------------------
# Step 2 – store schema (hash-deduplicated)
# ---------------------------------------------------------------------------

def _schema_hash(schema: dict) -> str:
    canonical = json.dumps(schema, sort_keys=True)
    return hashlib.sha256(canonical.encode()).hexdigest()


async def store_schema(db: AsyncSession, schema: dict) -> UUID:
    sh = _schema_hash(schema)
    result = await db.execute(
        select(models.TargetSchema).where(models.TargetSchema.schema_hash == sh)
    )
    existing = result.scalar_one_or_none()
    if existing:
        return existing.id

    schema_obj = models.TargetSchema(schema=schema, schema_hash=sh)
    db.add(schema_obj)
    await db.commit()
    await db.refresh(schema_obj)
    return schema_obj.id


# ---------------------------------------------------------------------------
# Step 3 – extract file content
# ---------------------------------------------------------------------------

def _extract_pdf_text(data: bytes) -> str:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    parts = []
    for page in reader.pages:
        text = page.extract_text()
        if text:
            parts.append(text)
    return "\n".join(parts)


def _extract_excel_text(data: bytes) -> str:
    import openpyxl

    wb = openpyxl.load_workbook(io.BytesIO(data), data_only=True)
    sections = []
    for sheet in wb.worksheets:
        rows = []
        for row in sheet.iter_rows(values_only=True):
            rows.append("\t".join("" if v is None else str(v) for v in row))
        sections.append(f"[Sheet: {sheet.title}]\n" + "\n".join(rows))
    return "\n\n".join(sections)


def _extract_docx_text(data: bytes) -> str:
    from docx import Document

    doc = Document(io.BytesIO(data))
    return "\n".join(p.text for p in doc.paragraphs)


def _extract_odf_text(data: bytes) -> str:
    from odf.opendocument import load
    from odf.text import P

    doc = load(io.BytesIO(data))
    parts = []
    for para in doc.getElementsByType(P):
        for node in para.childNodes:
            if node.nodeType == node.TEXT_NODE:
                parts.append(node.data)
    return "\n".join(parts)


def _extract_csv_text(data: bytes) -> str:
    import csv

    text = data.decode("utf-8", errors="replace")
    reader = csv.reader(io.StringIO(text))
    return "\n".join("\t".join(row) for row in reader)


async def _extract_with_vision(data: bytes, mime_type: str) -> str:
    encoded = base64.b64encode(data).decode()
    base64_url = f"data:{mime_type};base64,{encoded}"
    response = await litellm.acompletion(
        model=VISION_MODEL,
        messages=[
            {
                "role": "user",
                "content": [
                    {"type": "file", "file": {"file_data": base64_url}},
                    {
                        "type": "text",
                        "text": (
                            "Extract all text content from this document. "
                            "Return only the extracted text, preserving structure where possible."
                        ),
                    },
                ],
            }
        ],
    )
    return response.choices[0].message.content


async def _extract_content(
    data: bytes, filename: str
) -> tuple[str, str, str | None]:
    """Returns (content, extraction_type, extraction_model)."""
    suffix = Path(filename).suffix.lower()

    if suffix == ".pdf":
        text = _extract_pdf_text(data)
        if len(text.strip()) >= TEXT_EXTRACTION_THRESHOLD:
            return text, "text", None
        content = await _extract_with_vision(data, "application/pdf")
        return content, "model", VISION_MODEL

    if suffix == ".csv":
        return _extract_csv_text(data), "text", None
    if suffix == ".txt":
        return data.decode("utf-8", errors="replace"), "text", None
    if suffix in (".xlsx", ".xls"):
        return _extract_excel_text(data), "text", None
    if suffix == ".docx":
        return _extract_docx_text(data), "text", None
    if suffix in (".odt", ".ods", ".odp"):
        return _extract_odf_text(data), "text", None

    # Unknown type: try UTF-8, fall back to vision
    try:
        return data.decode("utf-8"), "text", None
    except UnicodeDecodeError:
        content = await _extract_with_vision(data, "application/octet-stream")
        return content, "model", VISION_MODEL


async def extract_file_content(
    db: AsyncSession, file_id: UUID
) -> tuple[UUID, str, str | None]:
    """Returns (file_content_id, extraction_type, extraction_model)."""
    result = await db.execute(
        select(models.FileContent).where(models.FileContent.file_id == file_id)
    )
    existing = result.scalar_one_or_none()
    if existing:
        return existing.id, existing.extraction_type.value, existing.extraction_model

    file_result = await db.execute(select(models.File).where(models.File.id == file_id))
    file_obj = file_result.scalar_one_or_none()
    if not file_obj:
        raise ValueError(f"File {file_id} not found")

    content, extraction_type, extraction_model = await _extract_content(
        file_obj.data, file_obj.name
    )

    fc = models.FileContent(
        file_id=file_id,
        content=content,
        extraction_type=models.ExtractionType(extraction_type),
        extraction_model=extraction_model,
    )
    db.add(fc)
    await db.commit()
    await db.refresh(fc)
    return fc.id, extraction_type, extraction_model


# ---------------------------------------------------------------------------
# Step 4 – extract structured data
# ---------------------------------------------------------------------------

async def _call_llm(content: str, schema: dict) -> dict:
    field_lines = []
    for key, type_str in schema.items():
        if type_str == "list":
            field_lines.append(f'  "{key}": array of strings')
        else:
            field_lines.append(f'  "{key}": string (null if not found)')

    prompt = (
        "Extract structured data from the document text below according to this schema.\n"
        "Return a JSON object with exactly these fields:\n"
        + "\n".join(field_lines)
        + "\n\nRules:\n"
        "- For list fields return a JSON array of strings.\n"
        "- For string fields return a string, or null if the information is absent.\n\n"
        f"Document text:\n{content}"
    )

    response = await litellm.acompletion(
        model=LLM_MODEL,
        messages=[{"role": "user", "content": prompt}],
        response_format={"type": "json_object"},
    )
    raw_content = response.choices[0].message.content
    if raw_content.startswith("```"):
        raw_content = "\n".join(raw_content.split("\n")[1:-1])
    data = json.loads(raw_content)
    return data


async def extract_structured_data(
    db: AsyncSession,
    file_content_id: UUID,
    target_schema_id: UUID,
) -> dict:
    result = await db.execute(
        select(models.StructuredData).where(
            models.StructuredData.file_content_id == file_content_id,
            models.StructuredData.target_schema_id == target_schema_id,
        )
    )
    existing = result.scalar_one_or_none()
    if existing:
        return existing.output

    fc_result = await db.execute(
        select(models.FileContent).where(models.FileContent.id == file_content_id)
    )
    fc = fc_result.scalar_one_or_none()
    if not fc:
        raise ValueError(f"FileContent {file_content_id} not found")

    schema_result = await db.execute(
        select(models.TargetSchema).where(models.TargetSchema.id == target_schema_id)
    )
    schema_obj = schema_result.scalar_one_or_none()
    if not schema_obj:
        raise ValueError(f"TargetSchema {target_schema_id} not found")

    output = await _call_llm(fc.content, schema_obj.schema)

    sd = models.StructuredData(
        file_content_id=file_content_id,
        target_schema_id=target_schema_id,
        output=output,
        extraction_model=LLM_MODEL,
    )
    db.add(sd)
    await db.commit()
    await db.refresh(sd)
    return sd.output
