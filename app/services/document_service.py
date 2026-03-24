from sqlalchemy.orm import Session
from datetime import datetime
from ..models import Document, ExtractedField, DocumentSummary, DocumentStatus, WorkflowState
from .ai_service import extract_fields, summarize_document, classify_urgency, route_workflow


def process_document(doc: Document, db: Session) -> Document:
    """
    Full pipeline:
    1. Extract structured fields from raw text
    2. Summarize and classify document
    3. Determine urgency and route to workflow state
    4. Persist everything to DB
    """
    doc.status = DocumentStatus.PROCESSING
    db.commit()

    try:
        # Step 1: Field extraction
        extracted = extract_fields(doc.raw_text or "")

        # Persist extracted fields
        for field_name, field_value in extracted.items():
            if field_value is None:
                continue
            val = str(field_value) if not isinstance(field_value, str) else field_value
            db.add(ExtractedField(
                document_id=doc.id,
                field_name=field_name,
                field_value=val,
                confidence=0.9 if field_name in ("title", "date", "amount") else 0.75
            ))

        # Step 2: Summarize
        summary_data = summarize_document(doc.raw_text or "")
        key_points = summary_data.get("key_points", [])

        db.add(DocumentSummary(
            document_id=doc.id,
            summary=summary_data.get("summary", ""),
            key_points=key_points,
            category=summary_data.get("category", "other")
        ))

        # Step 3: Route workflow
        workflow_state = route_workflow(summary_data)
        doc.workflow = WorkflowState(workflow_state)

        # Step 4: Mark complete
        doc.status = DocumentStatus.COMPLETED
        doc.processed_at = datetime.utcnow()
        db.commit()
        db.refresh(doc)

    except Exception as e:
        doc.status = DocumentStatus.FAILED
        db.commit()
        raise RuntimeError(f"Document processing failed: {e}")

    return doc


def get_document_with_results(doc_id: int, db: Session) -> dict:
    """Return document + all extractions + summary as a structured dict."""
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        return {}

    extractions = {
        f.field_name: f.field_value
        for f in db.query(ExtractedField).filter(ExtractedField.document_id == doc_id).all()
    }

    summary = db.query(DocumentSummary).filter(
        DocumentSummary.document_id == doc_id
    ).first()

    return {
        "id":           doc.id,
        "filename":     doc.filename,
        "status":       doc.status,
        "workflow":     doc.workflow,
        "uploaded_at":  doc.uploaded_at.isoformat() if doc.uploaded_at else None,
        "processed_at": doc.processed_at.isoformat() if doc.processed_at else None,
        "extractions":  extractions,
        "summary":      summary.summary if summary else None,
        "key_points":   summary.key_points if summary else [],
        "category":     summary.category if summary else None,
    }
