from sqlalchemy.orm import Session
from sqlalchemy import func
from app.models import Document, Prediction, Correction
from app.schemas import DocumentCreate, CorrectionRequest
from app.train_utils import extract_all_fields
from app.metrics_utils import compute_metrics
from datetime import datetime


DUMMY_PREDICTIONS = [
    {"field_name": "invoice_number", "value": "INV-2024-001", "confidence": 0.95},
    {"field_name": "date", "value": "2024-01-15", "confidence": 0.92},
    {"field_name": "total_amount", "value": "1250.00", "confidence": 0.88},
    {"field_name": "vendor_name", "value": "Acme Corp", "confidence": 0.90},
]


def create_document(db: Session, document: DocumentCreate) -> Document:
    """Create a document and insert 4 dummy predictions"""
    db_document = Document(
        name=document.name,
        content_text=document.content_text
    )
    db.add(db_document)
    db.flush()  # Get the document ID

    # Insert dummy predictions
    for pred_data in DUMMY_PREDICTIONS:
        prediction = Prediction(
            document_id=db_document.id,
            model_version="v0",
            field_name=pred_data["field_name"],
            value=pred_data["value"],
            confidence=pred_data["confidence"]
        )
        db.add(prediction)

    db.commit()
    db.refresh(db_document)
    return db_document


def get_documents(db: Session) -> list[Document]:
    """Get all documents"""
    return db.query(Document).order_by(Document.created_at.desc()).all()


def get_document_with_latest_predictions(db: Session, document_id: int):
    """Get document with latest predictions per field_name"""
    document = db.query(Document).filter(Document.id == document_id).first()
    if not document:
        return None

    # Subquery to get max created_at per field_name for this document
    subquery = (
        db.query(
            Prediction.field_name,
            func.max(Prediction.created_at).label("max_created_at")
        )
        .filter(Prediction.document_id == document_id)
        .group_by(Prediction.field_name)
        .subquery()
    )

    # Get latest predictions
    latest_predictions = (
        db.query(Prediction)
        .join(
            subquery,
            (Prediction.field_name == subquery.c.field_name) &
            (Prediction.created_at == subquery.c.max_created_at)
        )
        .filter(Prediction.document_id == document_id)
        .all()
    )

    return document, latest_predictions


def save_corrections(db: Session, document_id: int, correction_request: CorrectionRequest) -> list[Correction]:
    """Save corrections for a document"""
    # Verify document exists
    document = db.query(Document).filter(Document.id == document_id).first()
    if not document:
        return None
    
    saved_corrections = []
    for item in correction_request.corrections:
        correction = Correction(
            document_id=document_id,
            field_name=item.field_name,
            corrected_value=item.corrected_value,
            annotator=correction_request.annotator,
            time_spent_ms=correction_request.time_spent_ms
        )
        db.add(correction)
        saved_corrections.append(correction)
    
    db.commit()
    for correction in saved_corrections:
        db.refresh(correction)
    
    return saved_corrections


def get_corrections_for_document(db: Session, document_id: int) -> list[Correction]:
    """Get all corrections for a document"""
    return db.query(Correction).filter(Correction.document_id == document_id).order_by(Correction.created_at.desc()).all()


def export_all_corrections(db: Session):
    """Export all corrections with document info"""
    results = (
        db.query(
            Correction.document_id,
            Document.name.label("document_name"),
            Document.content_text,
            Correction.field_name,
            Correction.corrected_value,
            Correction.annotator,
            Correction.time_spent_ms,
            Correction.created_at
        )
        .join(Document, Correction.document_id == Document.id)
        .order_by(Correction.created_at.desc())
        .all()
    )
    return results


def get_latest_prediction_value(db: Session, document_id: int, field_name: str) -> str:
    """Get latest prediction value for a field (fallback)"""
    prediction = (
        db.query(Prediction)
        .filter(Prediction.document_id == document_id, Prediction.field_name == field_name)
        .order_by(Prediction.created_at.desc())
        .first()
    )
    return prediction.value if prediction else ""


def train_v1_model(db: Session) -> dict:
    """Train v1 model: extract fields using regex for documents with corrections"""
    # Get all corrected vendor names to use as hints
    corrected_vendors = set()
    vendor_corrections = db.query(Correction.corrected_value).filter(
        Correction.field_name == "vendor_name"
    ).all()
    corrected_vendors = {vc.corrected_value for vc in vendor_corrections if vc.corrected_value}
    
    # Get documents that have corrections
    doc_ids_with_corrections = db.query(Correction.document_id).distinct().all()
    doc_ids = [doc_id[0] for doc_id in doc_ids_with_corrections]
    
    if not doc_ids:
        return {"documents_processed": 0, "predictions_created": 0}
    
    documents = db.query(Document).filter(Document.id.in_(doc_ids)).all()
    
    predictions_created = 0
    fields = ["invoice_number", "date", "total_amount", "vendor_name"]
    
    for doc in documents:
        # Extract all fields using v1 logic
        extracted = extract_all_fields(doc.content_text, corrected_vendors)
        
        for field_name in fields:
            field_data = extracted[field_name]
            value = field_data["value"]
            confidence = field_data["confidence"]
            
            # Fallback to v0 prediction if extraction failed
            if not value or confidence < 0.5:
                fallback_value = get_latest_prediction_value(db, doc.id, field_name)
                if fallback_value:
                    value = fallback_value
                    confidence = 0.60
            
            # Insert new v1 prediction
            prediction = Prediction(
                document_id=doc.id,
                model_version="v1",
                field_name=field_name,
                value=value,
                confidence=confidence
            )
            db.add(prediction)
            predictions_created += 1
    
    db.commit()
    
    return {
        "documents_processed": len(documents),
        "predictions_created": predictions_created
    }


def get_evaluation_metrics(db: Session) -> dict:
    """Calculate evaluation metrics comparing v0 vs v1 against corrections"""
    # Get latest correction per (document_id, field_name)
    # Use subquery to find max created_at per (document_id, field_name)
    subquery = (
        db.query(
            Correction.document_id,
            Correction.field_name,
            func.max(Correction.created_at).label("max_created_at")
        )
        .group_by(Correction.document_id, Correction.field_name)
        .subquery()
    )
    
    # Get the actual correction rows with max created_at
    latest_corrections = (
        db.query(
            Correction.document_id,
            Correction.field_name,
            Correction.corrected_value,
            Correction.time_spent_ms
        )
        .join(
            subquery,
            (Correction.document_id == subquery.c.document_id) &
            (Correction.field_name == subquery.c.field_name) &
            (Correction.created_at == subquery.c.max_created_at)
        )
        .all()
    )
    
    if not latest_corrections:
        return compute_metrics([], {}, {})
    
    # Build dict of predictions for v0 and v1
    # For each (doc_id, field_name) in corrections, get latest prediction per version
    predictions_v0 = {}
    predictions_v1 = {}
    
    for doc_id, field_name, _, _ in latest_corrections:
        # Get latest v0 prediction
        v0_pred = (
            db.query(Prediction)
            .filter(
                Prediction.document_id == doc_id,
                Prediction.field_name == field_name,
                Prediction.model_version == "v0"
            )
            .order_by(Prediction.created_at.desc())
            .first()
        )
        if v0_pred:
            predictions_v0[(doc_id, field_name)] = (v0_pred.value, v0_pred.confidence)
        
        # Get latest v1 prediction
        v1_pred = (
            db.query(Prediction)
            .filter(
                Prediction.document_id == doc_id,
                Prediction.field_name == field_name,
                Prediction.model_version == "v1"
            )
            .order_by(Prediction.created_at.desc())
            .first()
        )
        if v1_pred:
            predictions_v1[(doc_id, field_name)] = (v1_pred.value, v1_pred.confidence)
    
    # Compute metrics
    return compute_metrics(latest_corrections, predictions_v0, predictions_v1)

