from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app import pipeline
from app.database import get_db
from app.schemas import SchemaCreateRequest, SchemaCreateResponse

router = APIRouter(prefix="/schemas", tags=["schemas"])


@router.post("", response_model=SchemaCreateResponse)
async def create_schema(
    request: SchemaCreateRequest,
    db: AsyncSession = Depends(get_db),
):
    schema_id = await pipeline.store_schema(db, request.schema)
    return {"schema_id": str(schema_id)}
