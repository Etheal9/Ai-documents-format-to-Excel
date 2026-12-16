# ADR 0002: Cloud Vision LLM (Gemini API) with Structured JSON Output

- **Status:** Accepted
- **Date:** 2026-12-15

## Context
Invoices, receipts, and purchase orders arrive in wildly inconsistent layouts: multi-column tables, skewed smartphone photos, thermal receipts, and multi-page PDFs. Traditional rule-based OCR + regex pipelines break on unseen vendor templates.

## Decision
Use the **Gemini API** (`google-genai` Python SDK) as the primary extraction engine, passing native PDFs and images directly to the multimodal model with a strict **Pydantic-backed JSON `response_schema`**.

## Consequences
- **Pros:**
  - Native PDF and image support eliminates fragile intermediate OCR-to-text conversion for complex tables.
  - Structured output guarantees schema conformance for Header Fields and Line Items.
  - Zero per-vendor template setup required for new suppliers.
- **Cons:**
  - Requires an active `GEMINI_API_KEY` and internet connectivity.
  - Document data is sent to the Gemini API (mitigated in UX by clear session controls and keeping local storage under user control).
