from typing import Dict, List, Optional
from pydantic import BaseModel, Field


class PredictRequest(BaseModel):
    url: str = Field(..., min_length=3, max_length=2048, description="Analiz edilecek şüpheli URL")


class UrlSummary(BaseModel):
    url_length: int
    hostname: str
    has_https: bool
    shannon_entropy: float
    subdomain_count: int
    suspicious_keywords: List[str]


class PredictResponse(BaseModel):
    url: str
    predicted_class: str
    is_safe: bool
    risk_level: str
    risk_score: float
    confidence: float
    class_probabilities: Dict[str, float]
    risk_factors: List[str]
    url_summary: UrlSummary
    latency_ms: float
    model_name: str
    reduction_method: str
    served_by: str
    saved_to_db: bool


class HealthResponse(BaseModel):
    status: str
    node: str
    model_loaded: bool
    model_name: Optional[str] = None
    db_connected: bool