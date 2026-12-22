from __future__ import annotations

from pydantic import BaseModel, Field


DEFAULT_FIELDS = [
    "vendor name",
    "vendor GSTIN / tax ID",
    "customer name",
    "customer GSTIN / tax ID",
    "invoice number",
    "invoice date",
    "payment due date",
    "purchase order number",
    "currency",
    "subtotal before tax",
    "tax breakdown by type and rate",
    "discounts and credits",
    "total amount due / outstanding balance",
    "payment terms and payment instructions",
]


class EvidenceField(BaseModel):
    name: str
    value: str | None = None
    confidence: float = Field(ge=0, le=1)
    page: int | None = Field(default=None, ge=1)
    evidence: str = ""
    note: str = ""


class LineItem(BaseModel):
    description: str
    quantity: str | None = None
    unit_price: str | None = None
    tax: str | None = None
    line_total: str | None = None
    page: int | None = Field(default=None, ge=1)
    evidence: str = ""


class AnalysisResult(BaseModel):
    summary: str
    extracted_fields: list[EvidenceField]
    line_items: list[LineItem]
    warnings: list[str]
    totals_check: str


class AnalyzeRequest(BaseModel):
    fields: list[str] = Field(min_length=1, max_length=40)
    instructions: str = Field(default="", max_length=5000)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)


class ChatResponse(BaseModel):
    answer: str


class DocumentResponse(BaseModel):
    id: str
    filename: str
    created_at: str
    analysis: AnalysisResult | None = None


class ErrorResponse(BaseModel):
    detail: str
