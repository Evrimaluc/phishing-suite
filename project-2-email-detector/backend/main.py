import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

# artifacts/ içindeki ortak modülleri import yoluna ekle
BASE_DIR = Path(__file__).resolve().parent
ARTIFACTS_DIR = BASE_DIR / "artifacts"
sys.path.insert(0, str(ARTIFACTS_DIR))

import autoencoder  # noqa: F401,E402 (joblib yükleme uyumluluğu)
from email_extractor import (  # noqa: E402
    clean_text_for_tfidf,
    combine_subject_body,
    extract_single_email_features,
)
from translator import translate_to_english_if_needed  # noqa: E402


SERVER_NODE = os.getenv("SERVER_NODE", "home-docker-server")
MONGO_URI = os.getenv("MONGO_URI", "mongodb://mongodb:27017/phishing_db").strip()
CORS_ORIGINS = [
    o.strip() for o in os.getenv("CORS_ORIGINS", "*").split(",") if o.strip()
]

app = FastAPI(
    title="Is It Phishing? — Email Threat API",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS if CORS_ORIGINS else ["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Model ve ön işleme bileşenlerini yükle
with open(ARTIFACTS_DIR / "model_metadata.json", "r", encoding="utf-8") as f:
    MODEL_META = json.load(f)

TFIDF = joblib.load(ARTIFACTS_DIR / "tfidf.joblib")
SCALER = joblib.load(ARTIFACTS_DIR / "scaler.joblib")
LABEL_ENCODER = joblib.load(ARTIFACTS_DIR / "label_encoder.joblib")
MODEL = joblib.load(ARTIFACTS_DIR / "best_model.joblib")
REDUCER = joblib.load(ARTIFACTS_DIR / "reducer.joblib") if MODEL_META.get("has_reducer") else None

CLASSES = list(LABEL_ENCODER.classes_)
PHISHING_IDX = CLASSES.index("phishing") if "phishing" in CLASSES else 1
DECISION_THRESHOLD = float(MODEL_META.get("decision_threshold", 0.76))
PROB_CAL = MODEL_META.get("probability_calibration", {})
CAL_TEMPERATURE = float(PROB_CAL.get("temperature", 1.0))
CAL_LOGIT_CAP = float(PROB_CAL.get("logit_cap", 0.0))


def _predict_calibrated_phishing_prob(X_final: np.ndarray) -> float:
    if hasattr(MODEL, "coefs_") and CAL_TEMPERATURE > 1.0 and CAL_LOGIT_CAP > 0.0:
        a = np.asarray(X_final, dtype=np.float64)
        for W, b in zip(MODEL.coefs_[:-1], MODEL.intercepts_[:-1]):
            a = np.maximum(0.0, a @ W + b)
        z = float((a @ MODEL.coefs_[-1] + MODEL.intercepts_[-1]).ravel()[0])
        bounded_z = CAL_LOGIT_CAP * float(np.tanh(z / CAL_LOGIT_CAP))
        prob = 1.0 / (1.0 + float(np.exp(-np.clip(bounded_z / CAL_TEMPERATURE, -60.0, 60.0))))
        return float(np.clip(prob, 0.01, 0.99))

    proba = MODEL.predict_proba(X_final)[0]
    return float(np.clip(proba[PHISHING_IDX], 0.01, 0.99))

# MongoDB bağlantısı (ev sunucusu Docker MongoDB — geçici kesintide API'yi düşürmez)
scans_collection = None
if MONGO_URI:
    try:
        from pymongo import MongoClient

        mongo_client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=2500)
        mongo_client.admin.command("ping")
        db_name = os.getenv("MONGO_DB_NAME", "phishing_db")
        scans_collection = mongo_client[db_name]["email_scans"]
        scans_collection.create_index([("timestamp", -1)])
    except Exception:
        scans_collection = None


class EmailPredictRequest(BaseModel):
    subject: str = Field(default="", max_length=500)
    body: str = Field(default="", max_length=50000)


def _merge_risk_factors(raw_factors: list[str], trans_factors: list[str]) -> list[str]:
    """Orijinal ve çevrilmiş metindeki risk faktörlerini kategori tekrarı olmadan birleştirir."""
    seen_prefixes = set()
    merged = []
    for factor in raw_factors + trans_factors:
        prefix = factor.split(":")[0].strip().lower()
        if prefix not in seen_prefixes:
            seen_prefixes.add(prefix)
            merged.append(factor)
    return merged


def _build_explainable_decision(phish_prob: float, risk_factors: list[str]) -> dict:
    """
    Açıklanabilir 3 seviyeli karar katmanı:
    - Yüksek Risk (Phishing): phish_prob >= DECISION_THRESHOLD (0.76)
    - Şüpheli (Suspicious)  : phish_prob >= 0.65 veya (phish_prob >= 0.35 ve >=2 risk faktörü)
    - Güvenli (Safe)        : diğer durumlar
    """
    raw_score = round(phish_prob * 100.0, 2)
    threshold_pct = round(DECISION_THRESHOLD * 100.0, 1)

    if phish_prob >= DECISION_THRESHOLD:
        risk_level = "high"
        label = "Phishing"
        label_tr = "Yüksek Risk (Phishing)"
        is_phishing = True
        risk_score = raw_score
    elif phish_prob >= max(0.48, DECISION_THRESHOLD - 0.12) or (phish_prob >= 0.30 and len(risk_factors) >= 2):
        risk_level = "medium"
        label = "Suspicious"
        label_tr = "Şüpheli"
        is_phishing = False
        # Risk faktörü sinyaliyle birlikte 35–75 Şüpheli bandında tutarlı skor
        risk_score = round(min(threshold_pct - 1.0, max(raw_score, 40.0 + len(risk_factors) * 5.0)), 2)
    else:
        risk_level = "low"
        label = "Safe"
        label_tr = "Güvenli"
        is_phishing = False
        risk_score = raw_score

    return {
        "label": label,
        "label_tr": label_tr,
        "risk_level": risk_level,
        "is_phishing": is_phishing,
        "risk_score": risk_score,
        "ml_probability": raw_score,
        "decision_threshold_pct": threshold_pct,
    }


@app.get("/health")
def health():
    return {
        "status": "ok",
        "service": "email-phishing-detector",
        "node": SERVER_NODE,
        "db_connected": scans_collection is not None,
        "model": MODEL_META["model_name"],
        "reduction": MODEL_META["reduction_method"],
        "n_features_used": MODEL_META["n_features_used"],
        "decision_threshold": DECISION_THRESHOLD,
    }


@app.get("/api/model-info")
def model_info():
    return {**MODEL_META, "node": SERVER_NODE}


@app.post("/api/predict")
def predict_email(req: EmailPredictRequest):
    combined_raw = combine_subject_body(req.subject, req.body)
    if len(combined_raw) < 5:
        raise HTTPException(
            status_code=400,
            detail="Analiz için en az 5 karakterlik konu veya e-posta içeriği girilmelidir.",
        )

    t0 = time.perf_counter()

    # 1) Dil tespiti ve İngilizce dışı dillerde otomatik çeviri
    tr_info = translate_to_english_if_needed(combined_raw)
    model_text = tr_info["model_text"]

    # 2) Yapısal öznitelik + açıklanabilir risk faktörleri
    # Ham e-postadan URL/HTML/büyük harf/orijinal dil tetikleyicilerini al
    raw_ml_vec, raw_risk_factors, summary = extract_single_email_features(combined_raw)

    if tr_info["translated"]:
        ml_vec, trans_risk_factors, trans_summary = extract_single_email_features(model_text)
        risk_factors = _merge_risk_factors(raw_risk_factors, trans_risk_factors)
        merged_kws = list(
            dict.fromkeys(summary["matched_keywords"] + trans_summary["matched_keywords"])
        )[:10]
        summary["matched_keywords"] = merged_kws
        summary["suspicious_keyword_count"] = len(merged_kws)
    else:
        ml_vec = raw_ml_vec
        risk_factors = raw_risk_factors

    # 3) TF-IDF (1200) + Yapısal (9) -> 1209 -> StandardScaler -> PCA (64) -> MLP
    X_struct = np.asarray([ml_vec], dtype=np.float32)
    X_tfidf = TFIDF.transform([clean_text_for_tfidf(model_text)]).toarray().astype(np.float32)
    X_full = np.hstack([X_struct, X_tfidf]).astype(np.float32)
    X_scaled = SCALER.transform(X_full).astype(np.float32)
    X_final = REDUCER.transform(X_scaled).astype(np.float32) if REDUCER is not None else X_scaled

    phish_prob = _predict_calibrated_phishing_prob(X_final)
    safe_prob = float(1.0 - phish_prob)

    decision = _build_explainable_decision(phish_prob, risk_factors)

    if not risk_factors and decision["risk_level"] == "low":
        risk_factors.append(
            "Belirgin oltalama kalıbı, baskı dili veya şüpheli bağlantı tespit edilmedi."
        )

    latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    response = {
        **decision,
        "probabilities": {
            "safe": round(safe_prob * 100.0, 2),
            "phishing": round(phish_prob * 100.0, 2),
        },
        "risk_factors": risk_factors,
        "suspicious_keywords": summary["matched_keywords"],
        "summary": summary,
        "language": {
            "detected": tr_info["detected_lang"],
            "translated_to_en": tr_info["translated"],
            "translation_error": tr_info["translation_error"],
        },
        "latency_ms": latency_ms,
        "model": f"{MODEL_META['model_name']} ({MODEL_META['reduction_method']} — {MODEL_META['n_features_used']}D)",
    }

    # 4) MongoDB'ye tarama geçmişi kaydı
    if scans_collection is not None:
        try:
            scans_collection.insert_one({
                "subject_preview": req.subject.strip()[:120],
                "body_preview": req.body.strip()[:240],
                "label": decision["label"],
                "risk_level": decision["risk_level"],
                "risk_score": decision["risk_score"],
                "ml_probability": decision["ml_probability"],
                "detected_lang": tr_info["detected_lang"],
                "translated_to_en": tr_info["translated"],
                "risk_factors": risk_factors,
                "suspicious_keywords": summary["matched_keywords"],
                "latency_ms": latency_ms,
                "timestamp": datetime.now(timezone.utc),
            })
        except Exception:
            pass

    return response


@app.get("/api/history")
def get_history(limit: int = 10):
    if scans_collection is None:
        return {"items": [], "db_connected": False}
    try:
        cursor = scans_collection.find({}, {"_id": 0}).sort("timestamp", -1).limit(min(limit, 50))
        items = list(cursor)
        for item in items:
            if isinstance(item.get("timestamp"), datetime):
                item["timestamp"] = item["timestamp"].isoformat()
        return {"items": items, "db_connected": True}
    except Exception:
        return {"items": [], "db_connected": False}


@app.get("/api/stats")
def get_stats():
    if scans_collection is None:
        return {"total_scans": 0, "by_level": {}, "db_connected": False}
    try:
        total = scans_collection.count_documents({})
        pipeline = [{"$group": {"_id": "$risk_level", "count": {"$sum": 1}}}]
        by_level = {doc["_id"]: doc["count"] for doc in scans_collection.aggregate(pipeline)}
        return {"total_scans": total, "by_level": by_level, "db_connected": True}
    except Exception:
        return {"total_scans": 0, "by_level": {}, "db_connected": False}