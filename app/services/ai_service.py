import os
import json
import re
from typing import Optional
from datetime import datetime

try:
    from openai import OpenAI
    _client = OpenAI(api_key=os.getenv("OPENAI_API_KEY", "")) if os.getenv("OPENAI_API_KEY") else None
except ImportError:
    _client = None

MODEL = "gpt-4o-mini"

FIELD_EXTRACTION_PROMPT = """
You are a document analysis AI. Extract key structured fields from the following document text.

Return ONLY a valid JSON object with these fields (use null if not found):
{{
  "title": "document title or subject",
  "date": "any date mentioned (ISO format if possible)",
  "author": "author or sender name",
  "recipient": "recipient name or organization",
  "amount": "any monetary amount",
  "reference_number": "any ID, case number, or reference",
  "deadline": "any deadline or due date",
  "action_required": "main action required (yes/no)",
  "key_entities": ["list", "of", "key", "named", "entities"]
}}

Document text:
{text}
"""

SUMMARY_PROMPT = """
You are a document intelligence AI. Analyze the following document and return ONLY a valid JSON object:
{{
  "summary": "2-3 sentence summary of the document",
  "category": "one of: contract, invoice, report, permit, compliance, correspondence, legal, technical, other",
  "key_points": ["bullet point 1", "bullet point 2", "bullet point 3"],
  "urgency": "high/medium/low",
  "recommended_workflow": "one of: intake, review, approved, rejected, archived"
}}

Document text:
{text}
"""

MOCK_EXTRACTION = {
    "title": "Sample Document",
    "date": "2025-01-15",
    "author": "John Smith",
    "recipient": "Acme Corp",
    "amount": "$5,000.00",
    "reference_number": "REF-2025-001",
    "deadline": "2025-02-01",
    "action_required": "yes",
    "key_entities": ["John Smith", "Acme Corp", "Q1 Report"]
}

MOCK_SUMMARY = {
    "summary": "This document outlines the terms of a service agreement between two parties, detailing deliverables, timelines, and payment schedules.",
    "category": "contract",
    "key_points": [
        "Service agreement effective January 2025",
        "Payment of $5,000 due February 1st",
        "Deliverables include quarterly reports"
    ],
    "urgency": "medium",
    "recommended_workflow": "review"
}


def _call_llm(prompt: str) -> Optional[str]:
    if not _client:
        return None
    try:
        response = _client.chat.completions.create(
            model=MODEL,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=1000,
            temperature=0.1
        )
        return response.choices[0].message.content
    except Exception as e:
        print(f"[AI] LLM call failed: {e}")
        return None


def _parse_json(text: str) -> Optional[dict]:
    try:
        clean = re.sub(r"```(?:json)?", "", text).strip()
        return json.loads(clean)
    except Exception:
        return None


def extract_fields(document_text: str) -> dict:
    """Extract structured fields from document text using LLM or mock fallback."""
    if _client:
        raw = _call_llm(FIELD_EXTRACTION_PROMPT.format(text=document_text[:4000]))
        if raw:
            parsed = _parse_json(raw)
            if parsed:
                return parsed
    # Fallback: basic regex extraction + mock
    result = dict(MOCK_EXTRACTION)
    # Try to pull a date from text
    date_match = re.search(r"\b(\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{2,4})\b", document_text)
    if date_match:
        result["date"] = date_match.group(1)
    amount_match = re.search(r"\$[\d,]+(?:\.\d{2})?", document_text)
    if amount_match:
        result["amount"] = amount_match.group(0)
    return result


def summarize_document(document_text: str) -> dict:
    """Generate summary, category, key points and workflow recommendation."""
    if _client:
        raw = _call_llm(SUMMARY_PROMPT.format(text=document_text[:4000]))
        if raw:
            parsed = _parse_json(raw)
            if parsed:
                return parsed
    return dict(MOCK_SUMMARY)


def classify_urgency(extracted: dict, summary: dict) -> str:
    """Simple rule-based urgency classifier layered on top of LLM output."""
    urgency = summary.get("urgency", "medium")
    deadline = extracted.get("deadline")
    action = extracted.get("action_required", "no")

    if deadline and action == "yes":
        return "high"
    if action == "yes":
        return "medium"
    return urgency


def route_workflow(summary: dict) -> str:
    """Determine workflow state from LLM recommendation and category rules."""
    category    = summary.get("category", "other")
    recommended = summary.get("recommended_workflow", "intake")
    urgency     = summary.get("urgency", "medium")

    # Override: legal and compliance docs always go to review first
    if category in ("legal", "compliance", "permit"):
        return "review"
    if urgency == "high":
        return "review"
    return recommended
