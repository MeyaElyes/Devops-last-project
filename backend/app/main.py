from fastapi import FastAPI, Depends, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from pathlib import Path
import os
from app.db import get_db, init_db
from app import crud
from app.schemas import (
    DocumentCreate,
    DocumentCreateResponse,
    DocumentListItem,
    DocumentDetail,
    PredictionDetail,
    CorrectionRequest,
    CorrectionResponse,
    CorrectionDetail,
    CorrectionExport,
    TrainResponse,
    MetricsResponse,
)

app = FastAPI(title="Document Extraction API")

# Frontend dist path (for Docker or local)
FRONTEND_DIST = os.environ.get("FRONTEND_DIST", "../frontend/dist")
FRONTEND_PATH = Path(__file__).parent.parent / FRONTEND_DIST


@app.on_event("startup")
def startup_event():
    """Initialize database on startup"""
    init_db()


@app.post("/documents", response_model=DocumentCreateResponse)
def create_document(document: DocumentCreate, db: Session = Depends(get_db)):
    """Create a new document with dummy predictions"""
    db_document = crud.create_document(db, document)
    return DocumentCreateResponse(id=db_document.id)


@app.get("/documents", response_model=list[DocumentListItem])
def list_documents(db: Session = Depends(get_db)):
    """Get all documents"""
    documents = crud.get_documents(db)
    return documents


@app.get("/documents/{document_id}", response_model=DocumentDetail)
def get_document(document_id: int, db: Session = Depends(get_db)):
    """Get document with latest predictions"""
    result = crud.get_document_with_latest_predictions(db, document_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Document not found")

    document, predictions = result
    latest_predictions = [
        PredictionDetail(
            field_name=p.field_name,
            value=p.value,
            confidence=p.confidence,
            model_version=p.model_version,
            created_at=p.created_at,
        )
        for p in predictions
    ]

    return DocumentDetail(
        id=document.id,
        name=document.name,
        content_text=document.content_text,
        created_at=document.created_at,
        latest_predictions=latest_predictions,
    )


@app.post("/documents/{document_id}/correct", response_model=CorrectionResponse)
def save_corrections(
    document_id: int,
    correction_request: CorrectionRequest,
    db: Session = Depends(get_db)
):
    """Save human corrections for a document"""
    saved = crud.save_corrections(db, document_id, correction_request)
    if saved is None:
        raise HTTPException(status_code=404, detail="Document not found")
    
    corrections = [
        CorrectionDetail(
            field_name=c.field_name,
            corrected_value=c.corrected_value,
            annotator=c.annotator,
            time_spent_ms=c.time_spent_ms,
            created_at=c.created_at,
        )
        for c in saved
    ]
    
    return CorrectionResponse(
        document_id=document_id,
        saved=len(saved),
        corrections=corrections,
    )


@app.get("/documents/{document_id}/corrections", response_model=list[CorrectionDetail])
def get_corrections(document_id: int, db: Session = Depends(get_db)):
    """Get all corrections for a document"""
    corrections = crud.get_corrections_for_document(db, document_id)
    return [
        CorrectionDetail(
            field_name=c.field_name,
            corrected_value=c.corrected_value,
            annotator=c.annotator,
            time_spent_ms=c.time_spent_ms,
            created_at=c.created_at,
        )
        for c in corrections
    ]


@app.get("/corrections/export", response_model=list[CorrectionExport])
def export_corrections(db: Session = Depends(get_db)):
    """Export all corrections with document info"""
    results = crud.export_all_corrections(db)
    return [
        CorrectionExport(
            document_id=r.document_id,
            document_name=r.document_name,
            content_text=r.content_text,
            field_name=r.field_name,
            corrected_value=r.corrected_value,
            annotator=r.annotator,
            time_spent_ms=r.time_spent_ms,
            created_at=r.created_at,
        )
        for r in results
    ]


@app.post("/train", response_model=TrainResponse)
def train_model(db: Session = Depends(get_db)):
    """Train v1 model using regex extraction on documents with corrections"""
    result = crud.train_v1_model(db)
    return TrainResponse(
        trained=True,
        model_version="v1",
        documents_processed=result["documents_processed"],
        predictions_created=result["predictions_created"]
    )


@app.get("/metrics", response_model=MetricsResponse)
def get_metrics(db: Session = Depends(get_db)):
    """Get evaluation metrics comparing v0 vs v1 predictions against corrections"""
    metrics = crud.get_evaluation_metrics(db)
    return MetricsResponse(**metrics)


# ============================================================================
# API ALIASES (for frontend /api/* calls)
# ============================================================================

@app.post("/api/documents", response_model=DocumentCreateResponse)
def api_create_document(document: DocumentCreate, db: Session = Depends(get_db)):
    return create_document(document, db)


@app.get("/api/documents", response_model=list[DocumentListItem])
def api_list_documents(db: Session = Depends(get_db)):
    return list_documents(db)


@app.get("/api/documents/{document_id}", response_model=DocumentDetail)
def api_get_document(document_id: int, db: Session = Depends(get_db)):
    return get_document(document_id, db)


@app.post("/api/documents/{document_id}/correct", response_model=CorrectionResponse)
def api_save_corrections(
    document_id: int,
    correction_request: CorrectionRequest,
    db: Session = Depends(get_db)
):
    return save_corrections(document_id, correction_request, db)


@app.get("/api/documents/{document_id}/corrections", response_model=list[CorrectionDetail])
def api_get_corrections(document_id: int, db: Session = Depends(get_db)):
    return get_corrections(document_id, db)


@app.get("/api/corrections/export", response_model=list[CorrectionExport])
def api_export_corrections(db: Session = Depends(get_db)):
    return export_corrections(db)


@app.post("/api/train", response_model=TrainResponse)
def api_train_model(db: Session = Depends(get_db)):
    return train_model(db)


@app.get("/api/metrics", response_model=MetricsResponse)
def api_get_metrics(db: Session = Depends(get_db)):
    return get_metrics(db)


# ============================================================================
# FRONTEND STATIC FILES (serve built Vue app)
# ============================================================================

# Mount static assets (js, css, etc.)
if FRONTEND_PATH.exists():
    assets_path = FRONTEND_PATH / "assets"
    if assets_path.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_path)), name="assets")
    
    # SPA fallback: serve index.html for non-API routes
    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str):
        # Don't serve index.html for API routes or docs
        if full_path.startswith("api/") or full_path.startswith("docs") or full_path.startswith("openapi.json"):
            raise HTTPException(status_code=404, detail="Not found")
        
        # Serve index.html for all other routes (SPA)
        index_file = FRONTEND_PATH / "index.html"
        if index_file.exists():
            return FileResponse(index_file)
        raise HTTPException(status_code=404, detail="Frontend not built")

