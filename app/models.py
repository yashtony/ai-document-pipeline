from sqlalchemy import Column, Integer, String, Text, DateTime, Enum as SAEnum, Float, ForeignKey, JSON
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
from datetime import datetime
import enum

Base = declarative_base()


class DocumentStatus(str, enum.Enum):
    PENDING    = "pending"
    PROCESSING = "processing"
    COMPLETED  = "completed"
    FAILED     = "failed"


class WorkflowState(str, enum.Enum):
    INTAKE   = "intake"
    REVIEW   = "review"
    APPROVED = "approved"
    REJECTED = "rejected"
    ARCHIVED = "archived"


class Document(Base):
    __tablename__ = "documents"

    id           = Column(Integer, primary_key=True, index=True)
    filename     = Column(String(255), nullable=False)
    file_type    = Column(String(50))
    raw_text     = Column(Text)
    status       = Column(SAEnum(DocumentStatus), default=DocumentStatus.PENDING)
    workflow     = Column(SAEnum(WorkflowState), default=WorkflowState.INTAKE)
    uploaded_at  = Column(DateTime, default=datetime.utcnow)
    processed_at = Column(DateTime, nullable=True)
    created_by   = Column(String(100), default="system")

    extractions = relationship("ExtractedField", back_populates="document", cascade="all, delete")
    summaries   = relationship("DocumentSummary", back_populates="document", cascade="all, delete")


class ExtractedField(Base):
    __tablename__ = "extracted_fields"

    id           = Column(Integer, primary_key=True, index=True)
    document_id  = Column(Integer, ForeignKey("documents.id"), nullable=False)
    field_name   = Column(String(100), nullable=False)
    field_value  = Column(Text)
    confidence   = Column(Float, default=1.0)
    extracted_at = Column(DateTime, default=datetime.utcnow)

    document = relationship("Document", back_populates="extractions")


class DocumentSummary(Base):
    __tablename__ = "document_summaries"

    id          = Column(Integer, primary_key=True, index=True)
    document_id = Column(Integer, ForeignKey("documents.id"), nullable=False)
    summary     = Column(Text, nullable=False)
    key_points  = Column(JSON)
    category    = Column(String(100))
    created_at  = Column(DateTime, default=datetime.utcnow)

    document = relationship("Document", back_populates="summaries")
