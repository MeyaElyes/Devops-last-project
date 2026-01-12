# HITL Document Extraction Demo

A minimal Human-in-the-Loop (HITL) document extraction system demonstrating the complete workflow: baseline predictions, human corrections, model retraining, and evaluation.

## Architecture

- **Backend**: FastAPI + SQLite (Python 3.11)
- **Frontend**: Vue 3 + Vite (SPA)
- **Database**: SQLite file-based (no server needed)

## Quick Start

### Option 1: Docker (Recommended for Demo)

```bash
# Build the Docker image
docker build -t hitl-app .

# Run the container
docker run -p 8000:8000 hitl-app
```

**Access the app:**

- UI: http://localhost:8000
- API docs: http://localhost:8000/docs

The Docker container serves both frontend and backend in a single process.

## Workflow

1. **Create Document** → Use "Add Document" in UI or API (system generates baseline predictions v0)
2. **Human Review** → Annotator corrects fields in UI
3. **Save Corrections** → Stored with annotator + time metadata
4. **Train Model** → Click "Train (v1)" to generate improved predictions
5. **Evaluate** → View metrics comparing v0 vs v1 performance

## Docker Details

### Build Process

The Dockerfile uses a multi-stage build:

1. **Stage 1** (Node): Builds Vue frontend → `/frontend/dist`
2. **Stage 2** (Python): Copies backend + built frontend, runs FastAPI

### Architecture

- Single FastAPI server on port 8000
- Serves API endpoints at `/api/*`
- Serves static frontend files at `/`
- SQLite database created at runtime in container

### Volume Mounting (Optional)

To persist the database across container restarts:

```bash
docker run -p 8000:8000 -v $(pwd)/data:/app/backend/app/data hitl-app
```

## Features

### Backend (8 Endpoints)

- `POST /documents` - Create document with baseline predictions
- `GET /documents` - List all documents
- `GET /documents/{id}` - Get document with latest predictions
- `POST /documents/{id}/correct` - Submit human corrections
- `GET /documents/{id}/corrections` - Get corrections for document
- `GET /corrections/export` - Export all corrections with document info
- `POST /train` - Train v1 model using regex extraction
- `GET /metrics` - Evaluate v0 vs v1 performance

### Frontend (Vue 3 SPA)

- Document selector dropdown
- Side-by-side view (content + editable fields)
- Confidence badges for predictions
- Change tracking (only save modified fields)
- Time tracking for annotations
- Train button (trigger v1 retraining)
- Metrics dashboard (F1 scores, auto-accept rate, avg time)

## Tech Stack

### Backend

- FastAPI 0.109.0
- SQLAlchemy 2.0.25 (ORM)
- SQLite (file-based database)
- Uvicorn 0.27.0 (ASGI server)
- Python 3.11

### Frontend

- Vue 3.4 (Composition API)
- Vite 5.0 (build tool)
- Vanilla CSS (no UI libraries)
- Fetch API (no axios)

## Project Structure

```
.
├── backend/
│   ├── app/
│   │   ├── main.py           # FastAPI endpoints
│   │   ├── models.py         # SQLAlchemy models
│   │   ├── schemas.py        # Pydantic schemas
│   │   ├── crud.py           # Database operations
│   │   ├── db.py             # Database setup
│   │   ├── train_utils.py    # Regex extraction logic
│   │   └── metrics_utils.py  # Evaluation metrics
│   ├── requirements.txt
│   └── README.md
│
├── frontend/
│   ├── src/
│   │   ├── App.vue          # Main component
│   │   ├── api.js           # API client
│   │   ├── styles.css       # Global styles
│   │   └── main.js          # Entry point
│   ├── package.json
│   ├── vite.config.js
│   └── index.html
│
└── README.md (this file)
```

## Database Schema

### Document

- id, name, content_text, created_at

### Prediction

- id, document_id (FK), model_version (v0/v1), field_name, value, confidence, created_at

### Correction

- id, document_id (FK), field_name, corrected_value, annotator, time_spent_ms, created_at

## Sample Metrics Output

```json
{
  "num_documents": 2,
  "num_corrections": 8,
  "pairs_evaluated": 8,
  "avg_time_per_correction_ms": 37500.0,
  "auto_accept_rate_after_v1": 0.75,
  "f1_v0": 0.0,
  "f1_v1": 0.75,
  "delta_f1": 0.75
}
```

## Development Notes

- No authentication (demo purposes)
- No pagination (suitable for small datasets)
- Regex-based extraction (no ML libraries)
- Simple normalization for evaluation
- SQLite (single file, no migrations)

## Next Steps (Not Implemented)

- Docker Compose setup
- React UI alternative
- Advanced ML model integration
- User authentication
- Batch processing
- Export to CSV
- Advanced filtering

---

## Documentation

📄 **PROJECT_REPORT.md** - Complete technical documentation & results  
📋 **README.md** - Quick start guide (this file)  
🐳 **Dockerfile** - Container deployment

---

**Status**: ✅ Complete and functional  
**Use Case**: HITL workflow demonstration and education
