"""Main pipeline entrypoint: accepts file + schema, runs all four steps."""

import asyncio
import json

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app import pipeline
from app.database import get_db
from app.schemas import ProcessResponse

router = APIRouter(prefix="/process", tags=["process"])


@router.post("", response_model=ProcessResponse)
async def process(
    file: UploadFile = File(...),
    schema: str = Form(...),  # JSON-serialised dict[str, "string"|"list"]
    db: AsyncSession = Depends(get_db),
):
    try:
        schema_dict = json.loads(schema)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=422, detail=f"Invalid schema JSON: {exc}")

    data = await file.read()

    # Steps 1 & 2 in parallel
    file_id, schema_id = await asyncio.gather(
        pipeline.store_file(db, file.filename, data, file.content_type),
        pipeline.store_schema(db, schema_dict),
    )

    # Step 3 – extract text / content
    try:
        fc_id, _, _ = await pipeline.extract_file_content(db, file_id)
    except ValueError as exc:
        raise HTTPException(status_code=500, detail=str(exc))

    # Step 4 – extract structured data
    try:
        output = await pipeline.extract_structured_data(db, fc_id, schema_id)
    except ValueError as exc:
        raise HTTPException(status_code=500, detail=str(exc))

    return {
        "file_id": str(file_id),
        "schema_id": str(schema_id),
        "file_content_id": str(fc_id),
        "structured_data": output,
    }
