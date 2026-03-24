# AI Document Processing Pipeline

A production-ready Python backend that ingests documents, extracts structured fields using LLM APIs (OpenAI), classifies documents, and routes them through intelligent workflows — all persisted to a PostgreSQL/SQLite database via SQLAlchemy.

## Tech Stack
`Python` `FastAPI` `SQLAlchemy` `PostgreSQL` `OpenAI API` `Docker` `Pytest`

## Features
- **LLM-powered field extraction** — title, date, amount, reference number, deadlines, named entities
- **Automatic document summarization** — key points, category classification, urgency scoring
- **Intelligent workflow routing** — routes documents to intake / review / approved / rejected / archived based on AI output + rule-based overrides
- **Full REST API** — CRUD for documents, workflow state updates, pipeline stats endpoint
- **Graceful fallback** — regex-based extraction if no API key is set (works out of the box)
- **20 automated tests** — unit tests for AI service, integration tests for all API endpoints
- **Dockerized** — runs with a single `docker-compose up`

## Architecture
```
POST /documents/     →  Upload document text
                     →  AI extracts fields (OpenAI or regex fallback)
                     →  AI summarizes and classifies
                     →  Rule engine routes to workflow state
                     →  All data persisted to DB
GET  /documents/{id} →  Full document + extractions + summary
PATCH /documents/{id}/workflow  →  Manual workflow override
GET  /documents/stats/summary   →  Pipeline statistics
```

## Quick Start
```bash
git clone https://github.com/yashtony/ai-document-pipeline
cd ai-document-pipeline
pip install -r requirements.txt

# Run without OpenAI (uses smart fallback)
uvicorn app.main:app --reload

# Run with OpenAI
OPENAI_API_KEY=your_key uvicorn app.main:app --reload

# Run tests
pytest tests/ -v

# Docker
docker build -t ai-doc-pipeline .
docker run -p 8000:8000 ai-doc-pipeline
```

## API Endpoints
| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| POST | /documents/ | — | Upload and process a document |
| GET | /documents/ | — | List all documents |
| GET | /documents/{id} | — | Get document + extractions + summary |
| PATCH | /documents/{id}/workflow | — | Update workflow state |
| DELETE | /documents/{id} | — | Delete document |
| GET | /documents/stats/summary | — | Pipeline statistics |

## Test Results
```
20 tests — 20 passed
Covers: field extraction, summarization, workflow routing,
        API CRUD, error handling, edge cases
```

## Author
Yash Shah — M.S. Computer Science, UT Arlington (May 2026)
