from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app import pipeline
from app.database import get_db
from app.schemas import ExtractStructuredRequest, StructuredDataResponse

router = APIRouter(prefix="/structured-data", tags=["extraction"])


@router.post("", response_model=StructuredDataResponse)
async def extract_structured(
    request: ExtractStructuredRequest,
    db: AsyncSession = Depends(get_db),
):
    try:
        output = await pipeline.extract_structured_data(
            db,
            UUID(request.file_content_id),
            UUID(request.schema_id),
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    return {"structured_data": output}
