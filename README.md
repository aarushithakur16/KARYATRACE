# KaryaTrace

**Track Every Material. Control Every Process.**  
Intelligent Manufacturing Material Tracking and Traceability Platform for Indian MSMEs.

---

## Overview

KaryaTrace digitises external job-work operations (CNC machining, plating, cutting, heat treatment, and finishing) between principal workshops and external job workers:

- **QR-Based Worker Portal (`/qr/:token`)**: External job workers scan a challan QR code on any mobile browser—without installing an app or creating an account—to confirm received quantities, report gate mismatches, submit partial returns, and upload weighbridge/slip photos.
- **Deterministic Reconciliation Engine**: Enforces `Dispatched = Good + Rework + Scrap + Process Loss + Pending + Variance`, supports kg-to-piece conversion rules, and transfers rework to good/scrap without double-counting.
- **Automated Dispute Detection**: Flags receipt mismatches, excess process loss, over-returns, conversion variances, and late/missing returns against configurable workshop tolerance rules.
- **Evidence & Tamper-Evident Audit Trail**: Stores uploaded evidence with SHA-256 checksums and maintains an append-only SHA-256 hash-chained audit log. *(Hash chaining provides tamper evidence for detecting altered/deleted records, not absolute immutability.)*
- **Operational Reports**: Preview and export CSV & PDF reports for Dispatch, Returns, Pending Material, Scrap & Loss, Worker Performance, Disputes, and Challan History. *(GST/ITC-04 formatting is planned as a future extension.)*

---

## Tech Stack

- **Frontend**: React, TypeScript, Vite, Tailwind CSS, Recharts, Lucide Icons (`127.0.0.1:5271`)
- **Backend**: Python FastAPI, SQLAlchemy, PyJWT, bcrypt, qrcode, ReportLab (`127.0.0.1:8271`)
- **Database**: SQLite for local prototype (`backend/karyatrace.db`), PostgreSQL-ready via `DATABASE_URL`

---

## Windows Local Setup & Startup

### Prerequisites
- Python 3.11+
- Node.js 20+ and npm

### 1. One-Click Startup (Recommended)
From the project root (`KARYATRACE`), run:
```bat
start_karyatrace.bat
```
The script verifies that ports `8271` and `5271` are free, sets up the environment if needed, and launches both servers.

### 2. Manual Startup (PowerShell / CMD)

**Backend (`http://127.0.0.1:8271`):**
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
copy .env.example .env
.\.venv\Scripts\uvicorn app.main:app --host 127.0.0.1 --port 8271
```

**Frontend (`http://127.0.0.1:5271`):**
```powershell
cd frontend
npm install
npm run dev
```

### Demo Credentials
On first startup with `SEED_DEMO_DATA=true`, KaryaTrace seeds a realistic Pune precision engineering workshop (`Apex Precision Engineering Pvt. Ltd.`) with 4 job workers, 4 materials, conversion rules, and 7 challans. If `DEMO_ADMIN_PASSWORD` is left as a placeholder in `.env`, random local demo passwords are generated and written to `backend/.demo_credentials.txt` (gitignored).

---

## Running Tests

```powershell
.\backend\.venv\Scripts\python -m pytest -c backend\pytest.ini backend\tests -v
```

Frontend typecheck & production build:
```powershell
cd frontend
npm run build
```

---

## Phase 2: AI & Advanced Manufacturing Intelligence Modules

All Phase 2 modules preserve Phase 1 records, APIs, ports (`5271` / `8271`), and the official Cream/White/Forest-Green/Sage-Green light theme:

- **AI Material Verification** (`/app/ai/verification`, `POST /api/ai/vision/verify`): OpenCV preprocessing + contour estimator (clearly labelled Demo Mode) or custom YOLO `.pt` weights via `YOLO_MODEL_PATH`, with annotated bounding-box previews and mandatory human confirmation.
- **Material Genealogy Engine** (`/app/ai/genealogy`, `/api/ai/genealogy/*`): Multi-stage parent-child batch tracking supporting splits, merges, heat-number preservation, and interactive stage flow.
- **Predictive Delay Prediction** (`/app/ai/predictions`, `GET /api/ai/predictions/delays`): scikit-learn (with OS-safe NumPy fallback) delay-risk and completion-date estimation trained on a documented synthetic MSME dataset (`is_synthetic_model=True`).
- **Explainable Intelligent Disputes** (`/app/ai/disputes`, `GET /api/ai/disputes/{id}/explain`, `GET /api/ai/disputes/{id}/report`): Side-by-side Principal vs Worker comparison, divergence stage isolation, missing evidence detection, and downloadable PDF dispute reports.
- **Working Capital Risk Intelligence** (`/app/ai/capital`, `GET /api/ai/working-capital`): Operational INR capital exposure estimates by job worker, disputed lots, and overdue challans.

See [AI_MODELS_AND_DATASETS.md](docs/AI_MODELS_AND_DATASETS.md) for model, dataset, and governance details.
