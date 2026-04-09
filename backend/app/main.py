from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routers import extraction, files, process, schemas

app = FastAPI(title="Document Data Extractor API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(files.router, prefix="/api")
app.include_router(schemas.router, prefix="/api")
app.include_router(extraction.router, prefix="/api")
app.include_router(process.router, prefix="/api")


@app.get("/health")
async def health():
    return {"status": "ok"}
