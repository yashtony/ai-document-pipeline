from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .database import init_db
from .routers import documents

app = FastAPI(
    title="AI Document Processing Pipeline",
    description="Ingests documents, extracts structured fields using LLMs, and routes them through intelligent workflows.",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup():
    init_db()


app.include_router(documents.router)


@app.get("/")
def root():
    return {
        "name":    "AI Document Processing Pipeline",
        "version": "1.0.0",
        "docs":    "/docs"
    }


@app.get("/health")
def health():
    return {"status": "ok"}
