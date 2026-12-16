# ADR 0001: Python FastAPI Backend + React/Vite/TypeScript Frontend

- **Status:** Accepted
- **Date:** 2026-12-15

## Context
We are building an AI Document-to-Spreadsheet application for accountants, distributors, and offices. The core UX requires a responsive **side-by-side review workspace** (zoomable multi-page PDF/image viewer next to an inline-editable spreadsheet grid) and a **visual column mapper** with drag-and-drop/reordering, while the backend needs strong Python libraries for AI SDKs, PDF/image handling, and `.xlsx` generation/parsing.

## Decision
Use a decoupled two-tier architecture:
- **Backend:** Python **FastAPI** with Pydantic v2, `google-genai`, `openpyxl`, `pypdf`, and `Pillow`.
- **Frontend:** **React + TypeScript + Vite + Tailwind CSS**.

## Consequences
- **Pros:**
  - Best-in-class Python ecosystem for Excel (`openpyxl`), PDF manipulation (`pypdf`), and typed AI schemas (`pydantic`).
  - Full UI control on the frontend for side-by-side PDF/image rendering, inline grid editing, math-mismatch highlighting, and custom column mapping (avoiding Streamlit's layout/state-rerun limitations).
  - Clean REST API boundary makes future CLI or batch integrations straightforward.
- **Cons:**
  - Requires running two dev processes (FastAPI server + Vite dev server) during development, or serving the built Vite bundle from FastAPI in production.
