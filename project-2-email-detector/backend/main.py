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

BASE_DIR = Path(__file__).resolve().parent
ARTIFACTS_DIR = BASE_DIR / "artifacts"
sys.path.insert(0, str(ARTIFACTS_DIR))

import autoencoder  # noqa: F401,E402
from email_extractor import (  # noqa: E402
    HTML_TAG_PATTERN,
    IP_URL_PATTERN,
    SHORTENER_PATTERN,
    clean_text_for_tfidf,
    combine_subject_body,
    extract_single_email_features,
)
from translator import translate_to_english_if_needed  # noqa: E402


SERVER_NODE = os.getenv("SERVER_NODE", "cloudevolution-home-server")
MONGO_URI = os.getenv("MONGO_URI", "mongodb://phishing-mongo:27017/phishing_db").strip()
CORS_ORIGINS = [
    o.strip() for o in os.getenv("CORS_ORIGINS", "*").split(",") if o.strip()
]

app = FastAPI(
    title="Is It Phishing? — Email Threat API",
    version="1.2.0",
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
DECISION_THRESHOLD = float(MODEL_META.get("decision_threshold", 0.71))

PROB_CAL = MODEL_META.get("probability_calibration", {})
CAL_TEMPERATURE = float(PROB_CAL.get("temperature", 1.3205))
# Monoton logit doygunluk sınırı (Accuracy, F1 ve ROC-AUC'u korur; %99/%1 kilitlenmesini önler)
SATURATION_CAP = 4.2


def _extract_raw_mlp_logit(X_final: np.ndarray) -> float:
    if hasattr(MODEL, "coefs_"):
        a = np.asarray(X_final, dtype=np.float64)
        for W, b in zip(MODEL.coefs_[:-1], MODEL.intercepts_[:-1]):
            a = np.maximum(0.0, a @ W + b)
        return float((a @ MODEL.coefs_[-1] + MODEL.intercepts_[-1]).ravel()[0])

    proba = float(np.clip(MODEL.predict_proba(X_final)[0][PHISHING_IDX], 1e-6, 1.0 - 1e-6))
    return float(np.log(proba / (1.0 - proba)))


# MongoDB bağlantısı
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
    seen_prefixes = set()
    merged = []
    for factor in raw_factors + trans_factors:
        prefix = factor.split(":")[0].strip().lower()
        if prefix not in seen_prefixes:
            seen_prefixes.add(prefix)
            merged.append(factor)
    return merged


def _build_calibrated_decision(
    raw_logit: float,
    tfidf_nnz: int,
    risk_factors: list[str],
    signals: dict,
) -> tuple[dict, float, bool]:
    """
    Fikir 1 + OOD Koruması:
    1) Strictly monotonic logit saturation (c=4.2, T*=1.3205) -> Accuracy/F1/AUC %100 korunur.
    2) OOD / Low-Vocabulary Uncertainty Shrinkage -> sıfır tehdit sinyali + <5 TF-IDF eşleşmesinde
       boş vektör kaynaklı yanlış pozitifleri engeller (kısa kişisel notlar & rastgele karakterler).
    3) Log-odds uzayında tek tutarlı posterior -> risk_score ve probabilities birebir uyumlu.
    """
    rf_count = len(risk_factors)
    has_threat_signal = (
        rf_count > 0
        or signals.get("url_count", 0) > 0
        or signals.get("html_tag_count", 0) > 0
    )

    # 1) Monoton logit doygunluğu + sıcaklık ölçekleme
    z_sat = SATURATION_CAP * float(np.tanh(raw_logit / SATURATION_CAP))
    z_cal = z_sat / max(CAL_TEMPERATURE, 1.0)

    # 2) OOD / düşük kelime kapsamı koruması
    ood_triggered = False
    if not has_threat_signal and tfidf_nnz < 5 and z_cal > 0.0:
        ood_triggered = True
        coverage = tfidf_nnz / 5.0
        z_cal = -1.9 + 0.7 * coverage + 0.12 * z_cal

    # 3) Üst kuyruk yumuşatma + yapısal kanıt log-odds güncellemesi
    if z_cal > 0.9:
        z_base = 0.9 + (z_cal - 0.9) * 0.33
    elif z_cal < -0.9:
        z_base = -0.9 + (z_cal + 0.9) * 0.81
    else:
        z_base = z_cal

    delta_ev = 0.0
    if signals.get("has_ip_url"):
        delta_ev += 0.50
    if signals.get("has_shortener_url"):
        delta_ev += 0.38
    if signals.get("html_tag_count", 0) >= 2:
        delta_ev += 0.30
    url_count = signals.get("url_count", 0)
    if url_count >= 2:
        delta_ev += 0.18
    elif url_count == 1:
        delta_ev += 0.10

    delta_ev += min(0.24, signals.get("n_urg", 0) * 0.08)
    delta_ev += min(0.28, signals.get("n_cred", 0) * 0.09)
    delta_ev += min(0.22, signals.get("n_fin", 0) * 0.08)
    delta_ev += min(0.20, signals.get("n_cta", 0) * 0.12)
    if signals.get("high_caps_or_excl"):
        delta_ev += 0.10

    z_post = float(np.clip(z_base + delta_ev, -3.1, 3.25))  # [%4.3, %96.3]
    p_post = float(1.0 / (1.0 + np.exp(-z_post)))

    risk_score = round(p_post * 100.0, 1)
    threshold_pct = round(DECISION_THRESHOLD * 100.0, 1)

    if p_post >= DECISION_THRESHOLD:
        risk_level = "high"
        label = "Phishing"
        label_tr = "Yüksek Risk (Phishing)"
        is_phishing = True
    elif p_post >= max(0.45, DECISION_THRESHOLD - 0.23) or (p_post >= 0.35 and rf_count >= 2):
        risk_level = "medium"
        label = "Suspicious"
        label_tr = "Şüpheli"
        is_phishing = False
    else:
        risk_level = "low"
        label = "Safe"
        label_tr = "Güvenli"
        is_phishing = False

    decision = {
        "label": label,
        "label_tr": label_tr,
        "risk_level": risk_level,
        "is_phishing": is_phishing,
        "risk_score": risk_score,
        "ml_probability": round(p_post * 100.0, 2),
        "decision_threshold_pct": threshold_pct,
    }
    return decision, p_post, ood_triggered


@app.get("/")
def root():
    return {
        "service": "email-phishing-detector",
        "status": "running",
        "health": "/health",
        "docs": "/docs",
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

    # 1) Doğrulanmış 3 sağlayıcılı otomatik çeviri + önbellek
    tr_info = translate_to_english_if_needed(combined_raw)
    model_text = tr_info["model_text"]

    # 2) Yapısal öznitelikler ve açıklanabilir risk faktörleri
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

    # 3) TF-IDF (1200) + Yapısal (9) -> 1209 -> StandardScaler -> PCA (64) -> Kalibre MLP
    X_struct = np.asarray([ml_vec], dtype=np.float32)
    X_tfidf = TFIDF.transform([clean_text_for_tfidf(model_text)]).toarray().astype(np.float32)
    tfidf_nnz = int(np.count_nonzero(X_tfidf))
    X_full = np.hstack([X_struct, X_tfidf]).astype(np.float32)
    X_scaled = SCALER.transform(X_full).astype(np.float32)
    X_final = REDUCER.transform(X_scaled).astype(np.float32) if REDUCER is not None else X_scaled

    raw_logit = _extract_raw_mlp_logit(X_final)

    signals = {
        "has_ip_url": bool(IP_URL_PATTERN.search(combined_raw)),
        "has_shortener_url": bool(SHORTENER_PATTERN.search(combined_raw)),
        "html_tag_count": len(HTML_TAG_PATTERN.findall(combined_raw)),
        "url_count": int(summary.get("url_count", 0)),
        "n_urg": max(raw_ml_vec[3], ml_vec[3]),
        "n_cred": max(raw_ml_vec[4], ml_vec[4]),
        "n_fin": max(raw_ml_vec[5], ml_vec[5]),
        "n_cta": max(raw_ml_vec[6], ml_vec[6]),
        "high_caps_or_excl": any(
            ("BÜYÜK HARF" in f or "ünlem" in f) for f in risk_factors
        ),
    }

    decision, p_post, ood_triggered = _build_calibrated_decision(
        raw_logit=raw_logit,
        tfidf_nnz=tfidf_nnz,
        risk_factors=risk_factors,
        signals=signals,
    )
    safe_prob = float(1.0 - p_post)

    if not risk_factors and decision["risk_level"] == "low":
        if ood_triggered:
            risk_factors.append(
                "Metin çok kısa veya belirgin bir bağlantı/oltalama örüntüsü içermiyor; tehdit sinyali tespit edilmedi."
            )
        else:
            risk_factors.append(
                "Belirgin oltalama kalıbı, baskı dili veya şüpheli bağlantı tespit edilmedi."
            )

    latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    response = {
        **decision,
        "probabilities": {
            "safe": round(safe_prob * 100.0, 2),
            "phishing": round(p_post * 100.0, 2),
        },
        "risk_factors": risk_factors,
        "suspicious_keywords": summary["matched_keywords"],
        "summary": summary,
        "language": {
            "detected": tr_info["detected_lang"],
            "translated_to_en": tr_info["translated"],
            "provider": tr_info["provider"],
            "translated_preview": tr_info["translated_preview"],
            "translation_error": tr_info["translation_error"],
        },
        "latency_ms": latency_ms,
        "model": f"{MODEL_META['model_name']} ({MODEL_META['reduction_method']} — {MODEL_META['n_features_used']}D)",
    }

    # 4) MongoDB tarama geçmişi kaydı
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