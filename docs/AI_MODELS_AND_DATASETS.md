# KaryaTrace Phase 2 — AI/ML Models, Datasets & Governance Documentation

This document details every AI/ML and intelligence module in KaryaTrace Phase 2, explicitly distinguishing **real runtime inference** from **demo/synthetic modes**.

---

## 1. Computer Vision — Automated Material Verification (`backend/app/ai/vision.py`)

### Runtime Modes
| Mode | Trigger | Model / Algorithm | Labelled in UI & API |
|---|---|---|---|
| **YOLO Inference (Real)** | `YOLO_MODEL_PATH` points to a valid `.pt` weights file and `ultralytics` is installed | Custom-trained Ultralytics YOLO object detector | `detection_mode = "yolo"` |
| **OpenCV Contour Estimator (Demo Mode)** | Default when `YOLO_MODEL_PATH` is unset | Real OpenCV preprocessing (grayscale, Gaussian blur, Otsu threshold + Canny edge fusion, morphological close, contour solidity scoring) | `detection_mode = "opencv_contour_demo"`, badge: **OpenCV Demo Mode** |

### Safety & Engineering Boundaries
- **Visual counting only**: Counts distinct visible items on a clean bench/tray. It does **not** certify physical weight, alloy grade, or dimensional tolerances.
- **No silent ledger edits**: Discrepancies flag `mismatch_flagged = True` and require explicit human confirmation (`POST /api/ai/vision/verifications/{id}/confirm`).
- **Evidence persistence**: Both the original uploaded image and the annotated bounding-box preview (`cv_*.jpg`) are stored and linked to the SHA-256 audit log.

---

## 2. Material Genealogy Engine (`backend/app/ai/genealogy.py`)

- **Model**: Relational parent-child graph (`MaterialBatch` + `BatchLineage` with `split`, `merge`, `process_transform` edges).
- **Capabilities**:
  - Split a master raw batch into child stage batches (`raw` → `cutting` → `machining` → `plating` → `finishing` → `finished`) while deducting available parent balance atomically.
  - Merge multiple source batches into a consolidated finished batch while preserving all parent batch IDs, heat numbers, and transferred quantities.
  - BFS graph traversal (`GET /api/ai/genealogy?root_batch_id=...`) returns upstream origins and downstream descendants.

---

## 3. Predictive Job Completion & Delay Prediction (`backend/app/ai/prediction.py`)

### Model & Training Dataset
- **Primary Models**: `scikit-learn` `RandomForestRegressor` (predicts delay days) and `GradientBoostingClassifier` (predicts delay risk probability).
- **OS-Safe Fallback**: If OS Application Control blocks `sklearn` C-extension `.pyd` DLLs (observed on some Windows hosts), a pure-NumPy L2 Ridge Regressor + Logistic Regression trained on the identical dataset is used transparently, and reported in `model_info.models`.
- **Training Dataset**: Deterministic 420-sample synthetic MSME job-work dataset (`seed=42`) with 7 features:
  1. `pending_qty` (kg)
  2. `process_complexity` (0.90–1.35)
  3. `worker_active_load` (active challans at worker)
  4. `worker_ontime_rate` (historical on-time ratio)
  5. `worker_prior_delays` (count of historical delayed jobs)
  6. `planned_lead_days`
  7. `days_elapsed_since_dispatch`
- **Transparency**: Every prediction returns `is_synthetic_model = True` and a clear disclaimer. No accuracy claims are fabricated; models must be evaluated against real labelled workshop history before contractual SLA use.

---

## 4. Explainable Intelligent Dispute Resolution (`backend/app/ai/dispute_explainer.py`)

- **Deterministic Core**: Quantities, tolerances, and reconciliation balances are computed strictly from Phase 1 `LedgerEvent` and `ChallanItem` records.
- **Explanation Layer**:
  - Default: **Deterministic Rule-Based Engine** (`engine_used = "rule_based"`) that isolates the divergence stage, compares Principal vs Worker records side-by-side, checks missing evidence files, and lists candidate causes.
  - Optional: When `AI_LLM_API_KEY` is configured, an external LLM drafts a concise neutral narrative (`engine_used = "llm_assisted"`).
- **Governance**: AI never modifies ledger quantities, decides financial liability, or settles disputes automatically.

---

## 5. Working Capital Risk Intelligence (`backend/app/ai/working_capital.py`)

- **Calculation**: Uses actual `Material.unit_cost_inr` × deterministic reconciliation balances (`dispatched`, `good`, `rework`, `pending`, `disputed`, `overdue`).
- **Disclosure**: All INR figures are explicitly labelled **Operational Estimates**, not audited financial statements.
