from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app import pipeline
from app.database import get_db
from app.schemas import FileContentResponse, FileUploadResponse

router = APIRouter(prefix="/files", tags=["files"])


@router.post("", response_model=FileUploadResponse)
async def upload_file(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    data = await file.read()
    file_id = await pipeline.store_file(db, file.filename, data, file.content_type)
    return {"file_id": str(file_id)}


@router.post("/{file_id}/content", response_model=FileContentResponse)
async def extract_content(
    file_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    try:
        fc_id, extraction_type, extraction_model = await pipeline.extract_file_content(
            db, file_id
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    return {
        "file_content_id": str(fc_id),
        "extraction_type": extraction_type,
        "extraction_model": extraction_model,
    }
