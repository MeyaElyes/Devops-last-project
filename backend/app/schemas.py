from pydantic import BaseModel
from datetime import datetime


class DocumentCreate(BaseModel):
    name: str
    content_text: str


class DocumentCreateResponse(BaseModel):
    id: int

    class Config:
        from_attributes = True


class DocumentListItem(BaseModel):
    id: int
    name: str
    created_at: datetime

    class Config:
        from_attributes = True


class PredictionDetail(BaseModel):
    field_name: str
    value: str
    confidence: float
    model_version: str
    created_at: datetime

    class Config:
        from_attributes = True


class DocumentDetail(BaseModel):
    id: int
    name: str
    content_text: str
    created_at: datetime
    latest_predictions: list[PredictionDetail]

    class Config:
        from_attributes = True


# Correction schemas
class CorrectionItem(BaseModel):
    field_name: str
    corrected_value: str


class CorrectionRequest(BaseModel):
    annotator: str
    time_spent_ms: int
    corrections: list[CorrectionItem]


class CorrectionDetail(BaseModel):
    field_name: str
    corrected_value: str
    annotator: str
    time_spent_ms: int
    created_at: datetime

    class Config:
        from_attributes = True


class CorrectionResponse(BaseModel):
    document_id: int
    saved: int
    corrections: list[CorrectionDetail]


class CorrectionExport(BaseModel):
    document_id: int
    document_name: str
    content_text: str
    field_name: str
    corrected_value: str
    annotator: str
    time_spent_ms: int
    created_at: datetime


class TrainResponse(BaseModel):
    trained: bool
    model_version: str
    documents_processed: int
    predictions_created: int


class MetricsResponse(BaseModel):
    num_documents: int
    num_corrections: int
    pairs_evaluated: int
    avg_time_per_correction_ms: float
    auto_accept_rate_after_v1: float
    f1_v0: float
    f1_v1: float
    delta_f1: float

