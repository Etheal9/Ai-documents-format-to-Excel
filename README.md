# AI Document-to-Spreadsheet Platform

A single-user local web application that turns batches of PDFs, JPGs, PNGs, and WebP images into verified, export-ready Excel workbooks formatted to your exact Excel structure.

Built with **FastAPI** (backend) + **React** + **Vite** + **Tailwind CSS** (frontend), using **Gemini Vision** for structured extraction and **openpyxl** for Excel generation.

---

## 📋 Features

- **Batch Upload & PDF Splitting:** Drag-and-drop multiple files; option to split multi-page PDFs by page
- **Duplicate Detection:** Warns on identical file uploads at ingest; flags matching supplier + document number pairs
- **Async Extraction:** Background worker pool streams live extraction status (`queued`, `processing`, `ready`, `failed`, `unsupported`)
- **Math Audit:** Deterministic verification of line math, subtotals, and grand totals (`passed` / `warning` / `mismatch`)
- **Side-by-Side Review:** Zoomable document preview next to editable header fields and line-item grid
- **Mapping Profiles:** Built-in profiles (Standard Two-Sheet, Flat Line-Item Table, QuickBooks Import, Xero Import) plus a visual builder
- **Template Preservation:** Upload a company `.xlsx` template; exports preserve title blocks, styling, formulas, and extra tabs
- **Mixed-Currency Export:** Export approved documents with explicit per-row currency, no hardcoded `$`
- **Session Persistence:** SQLite-backed state survives browser refreshes
- **Clear Session:** One-click cleanup of uploads and source documents while keeping saved profiles/templates

---

## 🛠️ Quick Start

### 1. Prerequisites

- **Python 3.11+** (backend)
- **Node.js 18+** (frontend)
- **Gemini API key** (from [Google AI Studio](https://aistudio.google.com/))

### 2. Clone the Repository

```bash
git clone https://github.com/Etheal9/Ai-documents-format-to-Excel.git
cd Ai-documents-format-to-Excel
```

### 3. Configure Environment

Copy the example env file and add your API key:

```bash
cp .env.example .env
```

Edit `.env` and set `GEMINI_API_KEY`:

```dotenv
GEMINI_API_KEY=your_gemini_api_key_here
```

### 4. Install & Run Backend

```bash
cd backend
pip install -r requirements.txt
python -m uvicorn app.main:app --reload --port 8000
```

Backend runs at **`http://localhost:8000`**.

### 5. Install & Run Frontend

```bash
cd frontend
npm install
npm run dev
```

Frontend runs at **`http://localhost:5173`**.

---

## 🧪 Running Tests

### Backend Tests

```bash
cd backend
python -m pytest tests/ -v
```

### Frontend Tests

```bash
cd frontend
npx vitest run
```

### TypeScript Type Check

```bash
cd frontend
npx tsc --noEmit
```

---

## 📁 Project Structure

```
backend/
  app/
    main.py          # FastAPI app & all API endpoints
    db.py            # SQLite operations + clear_session()
    excel.py         # Template-preserving export logic
    models.py        # Pydantic models (includes template_path)
    config.py        # Settings (uploads_dir, templates_dir, db_path)
  tests/             # Pytest test suite (tickets #01–#09)
  data/              # SQLite DB + uploads (created at runtime)

frontend/
  src/
    App.tsx          # Main app UI (Clear Session + Export)
    api.ts           # Fetch wrappers for all endpoints
    components/
      DocumentReviewPanel.tsx   # Side-by-side review + audit badges
      MappingProfileBuilder.tsx   # Visual profile builder
    __tests__/       # Vitest test suite (tickets #01–#05, #12)
    types.ts         # TypeScript type definitions
  package.json
```

---

## 🔑 Environment Variables

| Variable | Required | Description | Example |
|----------|----------|-------------|---------|
| `GEMINI_API_KEY` | Yes | Gemini Vision API key | `AIzaSyXXXXXX` |
| `GEMINI_MODEL` | No | Gemini model name | `gemini-2.5-flash` |
| `DATA_DIR` | No | Local data directory | `./data` |

See `.env.example` for the full template.

---

## 📖 API Reference

### Uploads
| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/uploads` | Upload files (PDF, JPG, PNG, WebP) |
| `GET` | `/api/documents` | List all source documents |
| `PATCH` | `/api/documents/{id}` | Update header/line items |
| `PATCH` | `/api/documents/{id}/review` | Set review status (`pending`/`approved`/`excluded`) |
| `POST` | `/api/documents/approve-passed` | Approve all docs with `passed` audit status |
| `POST` | `/api/documents/{id}/retry` | Retry a failed extraction |

### Mapping Profiles
| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/mapping-profiles` | List all profiles |
| `POST` | `/api/mapping-profiles` | Create a custom profile |
| `PUT` | `/api/mapping-profiles/{id}` | Update a profile |
| `DELETE` | `/api/mapping-profiles/{id}` | Delete a profile |
| `POST` | `/api/mapping-profiles/template` | Ingest a `.xlsx` template |

### Export & Session
| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/export` | Generate exported workbook (approved docs only) |
| `POST` | `/api/session/clear` | Clear all uploads/source documents |

---

## 🗳️ User Journey

1. **Upload** → Drag PDFs/images onto the drop zone; choose "Split PDF by Page" if needed
2. **Extract** → Watch statuses move from `queued` → `processing` → `ready` (live polling)
3. **Audit** → Review math audit badges (`passed` / `warning` / `mismatch`)
4. **Review** → Open side-by-side panel; edit header fields and line items; set Review Status
5. **Approve** → Click "Approve all passed" or individually approve `mismatch` docs
6. **Export** → Select a Mapping Profile and download `exported-workbook.xlsx`
7. **Cleanup** → Click "Clear Session" to purge uploads while keeping profiles/templates

---

## 🎯 Built-In Mapping Profiles

| Profile | Description |
|---------|-------------|
| **Standard Two-Sheet** | Summary sheet (document-level) + Line Items sheet |
| **Flat Line-Item Table** | Single flat table with header + line item columns |
| **QuickBooks Import** | QuickBooks-compatible bills format |
| **Xero Import** | Xero-compatible bills format |

Custom profiles can be created via the visual builder in the UI.

---

## 🔐 Security Notes

- No authentication or multi-tenancy (single-user local app)
- `GEMINI_API_KEY` is server-side only (never exposed to browser)
- All files stored locally in `data/uploads/`
- SQLite database at `data/app.db`

---

## 📄 License

MIT License