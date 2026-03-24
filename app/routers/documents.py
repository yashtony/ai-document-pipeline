from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional
from ..database import get_db
from ..models import Document, DocumentStatus, WorkflowState
from ..services.document_service import process_document, get_document_with_results

router = APIRouter(prefix="/documents", tags=["documents"])


# ─── Schemas ─────────────────────────────────────────────────────────────────

class DocumentCreate(BaseModel):
    filename: str
    raw_text: str
    file_type: Optional[str] = "text"
    created_by: Optional[str] = "api"


class WorkflowUpdate(BaseModel):
    workflow: str


class DocumentResponse(BaseModel):
    id: int
    filename: str
    status: str
    workflow: str
    uploaded_at: Optional[str]
    processed_at: Optional[str]

    class Config:
        from_attributes = True


# ─── Endpoints ───────────────────────────────────────────────────────────────

@router.post("/", response_model=dict, status_code=201)
def upload_document(payload: DocumentCreate, db: Session = Depends(get_db)):
    """Upload a document and trigger the full AI processing pipeline."""
    doc = Document(
        filename=payload.filename,
        raw_text=payload.raw_text,
        file_type=payload.file_type,
        created_by=payload.created_by
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)

    # Run AI pipeline
    processed = process_document(doc, db)
    return get_document_with_results(processed.id, db)


@router.get("/", response_model=list)
def list_documents(
    status: Optional[str] = None,
    workflow: Optional[str] = None,
    limit: int = 50,
    db: Session = Depends(get_db)
):
    """List all documents with optional status/workflow filters."""
    query = db.query(Document)
    if status:
        query = query.filter(Document.status == status)
    if workflow:
        query = query.filter(Document.workflow == workflow)
    docs = query.order_by(Document.uploaded_at.desc()).limit(limit).all()
    return [get_document_with_results(d.id, db) for d in docs]


@router.get("/{doc_id}", response_model=dict)
def get_document(doc_id: int, db: Session = Depends(get_db)):
    """Get a single document with all extractions and summary."""
    result = get_document_with_results(doc_id, db)
    if not result:
        raise HTTPException(status_code=404, detail="Document not found")
    return result


@router.patch("/{doc_id}/workflow", response_model=dict)
def update_workflow(doc_id: int, payload: WorkflowUpdate, db: Session = Depends(get_db)):
    """Manually update a document's workflow state."""
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    try:
        doc.workflow = WorkflowState(payload.workflow)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid workflow state: {payload.workflow}")
    db.commit()
    return get_document_with_results(doc_id, db)


@router.delete("/{doc_id}", status_code=204)
def delete_document(doc_id: int, db: Session = Depends(get_db)):
    """Delete a document and all associated extractions."""
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    db.delete(doc)
    db.commit()


@router.get("/stats/summary", response_model=dict)
def pipeline_stats(db: Session = Depends(get_db)):
    """Return pipeline statistics across all documents."""
    total     = db.query(Document).count()
    completed = db.query(Document).filter(Document.status == DocumentStatus.COMPLETED).count()
    failed    = db.query(Document).filter(Document.status == DocumentStatus.FAILED).count()
    pending   = db.query(Document).filter(Document.status == DocumentStatus.PENDING).count()

    workflow_counts = {}
    for state in WorkflowState:
        workflow_counts[state.value] = db.query(Document).filter(
            Document.workflow == state
        ).count()

    return {
        "total_documents": total,
        "completed":       completed,
        "failed":          failed,
        "pending":         pending,
        "success_rate":    round(completed / total * 100, 1) if total else 0,
        "by_workflow":     workflow_counts
    }
