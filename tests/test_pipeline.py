import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.database import get_db
from app.models import Base

# Use in-memory SQLite for tests
TEST_DB = "sqlite:///./test.db"
engine = create_engine(TEST_DB, connect_args={"check_same_thread": False})
TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
    db = TestingSession()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db
Base.metadata.create_all(bind=engine)
client = TestClient(app)

SAMPLE_TEXT = """
CONTRACT AGREEMENT
Date: 2025-03-15
Reference: REF-2025-042
Between: Acme Corp and Beta LLC
Amount: $12,500.00
Deadline: 2025-04-01
This agreement outlines the terms for software development services.
Action Required: Yes - please review and sign by the deadline.
"""


# ─── Health & Root ────────────────────────────────────────────────────────────

def test_root():
    r = client.get("/")
    assert r.status_code == 200
    assert "AI Document Processing Pipeline" in r.json()["name"]


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


# ─── Document Upload & Processing ─────────────────────────────────────────────

def test_upload_document():
    r = client.post("/documents/", json={
        "filename": "test_contract.txt",
        "raw_text": SAMPLE_TEXT,
        "file_type": "text"
    })
    assert r.status_code == 201
    data = r.json()
    assert data["filename"] == "test_contract.txt"
    assert data["status"] == "completed"
    assert "extractions" in data
    assert "summary" in data


def test_upload_sets_workflow():
    r = client.post("/documents/", json={
        "filename": "permit_doc.txt",
        "raw_text": "This is a compliance permit document requiring review.",
        "file_type": "text"
    })
    assert r.status_code == 201
    data = r.json()
    assert data["workflow"] in ["intake", "review", "approved", "rejected", "archived"]


def test_upload_extracts_fields():
    r = client.post("/documents/", json={
        "filename": "invoice.txt",
        "raw_text": SAMPLE_TEXT,
        "file_type": "text"
    })
    assert r.status_code == 201
    extractions = r.json()["extractions"]
    assert isinstance(extractions, dict)
    assert len(extractions) > 0


# ─── List & Get ───────────────────────────────────────────────────────────────

def test_list_documents():
    r = client.get("/documents/")
    assert r.status_code == 200
    assert isinstance(r.json(), list)


def test_get_document():
    # Upload first
    upload = client.post("/documents/", json={
        "filename": "get_test.txt",
        "raw_text": SAMPLE_TEXT
    })
    doc_id = upload.json()["id"]
    r = client.get(f"/documents/{doc_id}")
    assert r.status_code == 200
    assert r.json()["id"] == doc_id


def test_get_document_not_found():
    r = client.get("/documents/99999")
    assert r.status_code == 404


def test_list_filter_by_status():
    r = client.get("/documents/?status=completed")
    assert r.status_code == 200
    for doc in r.json():
        assert doc["status"] == "completed"


# ─── Workflow Update ──────────────────────────────────────────────────────────

def test_update_workflow():
    upload = client.post("/documents/", json={
        "filename": "workflow_test.txt",
        "raw_text": SAMPLE_TEXT
    })
    doc_id = upload.json()["id"]
    r = client.patch(f"/documents/{doc_id}/workflow", json={"workflow": "approved"})
    assert r.status_code == 200
    assert r.json()["workflow"] == "approved"


def test_update_workflow_invalid():
    upload = client.post("/documents/", json={
        "filename": "bad_workflow.txt",
        "raw_text": "test"
    })
    doc_id = upload.json()["id"]
    r = client.patch(f"/documents/{doc_id}/workflow", json={"workflow": "nonexistent"})
    assert r.status_code == 400


# ─── Delete ───────────────────────────────────────────────────────────────────

def test_delete_document():
    upload = client.post("/documents/", json={
        "filename": "delete_me.txt",
        "raw_text": "to be deleted"
    })
    doc_id = upload.json()["id"]
    r = client.delete(f"/documents/{doc_id}")
    assert r.status_code == 204
    r2 = client.get(f"/documents/{doc_id}")
    assert r2.status_code == 404


# ─── Stats ────────────────────────────────────────────────────────────────────

def test_pipeline_stats():
    r = client.get("/documents/stats/summary")
    assert r.status_code == 200
    data = r.json()
    assert "total_documents" in data
    assert "success_rate" in data
    assert "by_workflow" in data
    assert data["total_documents"] >= 0


# ─── AI Service Unit Tests ────────────────────────────────────────────────────

def test_extract_fields_returns_dict():
    from app.services.ai_service import extract_fields
    result = extract_fields(SAMPLE_TEXT)
    assert isinstance(result, dict)
    assert len(result) > 0


def test_summarize_returns_summary_key():
    from app.services.ai_service import summarize_document
    result = summarize_document(SAMPLE_TEXT)
    assert "summary" in result
    assert "category" in result
    assert "key_points" in result


def test_route_workflow_legal():
    from app.services.ai_service import route_workflow
    result = route_workflow({"category": "legal", "urgency": "low", "recommended_workflow": "intake"})
    assert result == "review"


def test_route_workflow_high_urgency():
    from app.services.ai_service import route_workflow
    result = route_workflow({"category": "other", "urgency": "high", "recommended_workflow": "intake"})
    assert result == "review"


def test_classify_urgency_high():
    from app.services.ai_service import classify_urgency
    result = classify_urgency(
        {"deadline": "2025-04-01", "action_required": "yes"},
        {"urgency": "medium"}
    )
    assert result == "high"


def test_classify_urgency_low():
    from app.services.ai_service import classify_urgency
    result = classify_urgency(
        {"deadline": None, "action_required": "no"},
        {"urgency": "low"}
    )
    assert result == "low"
