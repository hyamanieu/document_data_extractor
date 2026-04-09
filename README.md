# Document Data Extractor

Extracts structured data from documents (PDF, Word, Excel, CSV, plain text) using AI models.

Notes on the building of the app can be found in [NOTES.MD](./NOTES.md). The instruction give to claude to lay out the architecture of the app can be found in [ARCHI.md](./ARCHI.md).

## Prerequisites

- Docker and Docker Compose
- An Anthropic API key (or another provider supported by litellm)

## Setup

```bash
cp .env.template .env
# Edit .env and set ANTHROPIC_API_KEY (and optionally other values)
```

## Run

```bash
docker compose up --build
```

| Service  | URL                            |
|----------|--------------------------------|
| Frontend | http://localhost:5006          |
| Backend  | http://localhost:8000          |
| API docs | http://localhost:8000/docs     |

## Usage

1. Open the frontend at http://localhost:5006
2. Drop or select a document
3. Adjust the extraction schema if needed (add/remove fields, choose `string` or `list` type)
4. Click **Extract Data** — progress is shown for each pipeline step
5. Download the result as YAML or JSON

## Development

Code is mounted into the containers; changes to Python files take effect immediately (uvicorn and Panel both run with `--reload` / `--autoreload`).

```bash
# Run a migration after changing models
docker compose exec backend alembic upgrade head

# Auto-generate a migration from model changes
docker compose exec backend alembic revision --autogenerate -m "description"
```

## Architecture

```
compose.yaml
backend/          # FastAPI + SQLAlchemy + Alembic + litellm
frontend/         # Panel app
examples/
  input/          # Sample PDF documents
  output/         # Example extracted YAML
```

The pipeline has four steps (steps 1 and 2 run in parallel):

1. Store file (hash-deduplicated)
2. Store schema (hash-deduplicated)
3. Extract text from the file (pypdf / standard libraries, falls back to vision model for low-text PDFs)
4. Extract structured data from text with an LLM

Each step is idempotent — re-uploading the same file/schema returns the existing record.
