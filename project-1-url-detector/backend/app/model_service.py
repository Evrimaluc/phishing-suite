import json
import sys
import time
from typing import Any, Dict
import joblib
import numpy as np

from app.config import ARTIFACTS_DIR, SERVER_NODE

if str(ARTIFACTS_DIR) not in sys.path:
    sys.path.insert(0, str(ARTIFACTS_DIR))

from feature_extractor import (  # noqa: E402
    canonicalize_url,
    extract_single_url_features,
    sanitize_raw_url,
)

# Siber güvenlik etki şiddetine göre sınıf risk ağırlıkları
CLASS_SEVERITY_WEIGHTS: Dict[str, float] = {
    "benign": 0.00,
    "defacement": 0.70,
    "phishing": 0.90,
    "malware": 1.00,
}

# Backend ve Frontend için ortak risk eşikleri
SAFE_MAX_RISK = 35.0
HIGH_RISK_THRESHOLD = 65.0


class UrlModelService:
    def __init__(self):
        self.loaded: bool = False
        self.tfidf = None
        self.scaler = None
        self.reducer = None
        self.model = None
        self.label_encoder = None
        self.metadata: Dict[str, Any] = {}

    def load(self):
        meta_path = ARTIFACTS_DIR / "model_metadata.json"
        if not meta_path.exists():
            raise FileNotFoundError(f"Model metadata bulunamadı: {meta_path}")

        with open(meta_path, "r", encoding="utf-8") as f:
            self.metadata = json.load(f)

        self.tfidf = joblib.load(ARTIFACTS_DIR / "tfidf.joblib")
        self.scaler = joblib.load(ARTIFACTS_DIR / "scaler.joblib")
        self.label_encoder = joblib.load(ARTIFACTS_DIR / "label_encoder.joblib")
        self.model = joblib.load(ARTIFACTS_DIR / "best_model.joblib")

        reducer_path = ARTIFACTS_DIR / "reducer.joblib"
        if self.metadata.get("has_reducer") and reducer_path.exists():
            self.reducer = joblib.load(reducer_path)
        else:
            self.reducer = None

        self.loaded = True
        print(
            f"[ML] Model yüklendi: {self.metadata.get('model_name')} "
            f"({self.metadata.get('reduction_method')} - {self.metadata.get('n_features_used')} boyut)"
        )

    def predict(self, raw_url: str) -> Dict[str, Any]:
        if not self.loaded:
            raise RuntimeError("Model henüz yüklenmedi.")

        t0 = time.perf_counter()
        url = sanitize_raw_url(raw_url)
        canonical = canonicalize_url(url)

        lex_features, risk_factors, url_summary = extract_single_url_features(url)
        X_lex = np.asarray([lex_features], dtype=np.float32)

        X_tfidf = self.tfidf.transform([canonical]).toarray().astype(np.float32)

        X_raw = np.hstack([X_lex, X_tfidf]).astype(np.float32)
        X_scaled = self.scaler.transform(X_raw).astype(np.float32)

        X_final = self.reducer.transform(X_scaled) if self.reducer is not None else X_scaled

        probs = self.model.predict_proba(X_final)[0]
        classes = self.label_encoder.classes_.tolist()
        class_probs = {cls: round(float(p) * 100.0, 2) for cls, p in zip(classes, probs)}

        best_idx = int(np.argmax(probs))
        predicted_class = classes[best_idx]
        confidence = round(float(probs[best_idx]) * 100.0, 2)

        # Şiddet ağırlıklı beklenen risk skoru: 100 * sum(w_c * P(c))
        weighted_risk = sum(
            CLASS_SEVERITY_WEIGHTS.get(cls, 0.85) * float(p)
            for cls, p in zip(classes, probs)
        )
        risk_score = round(min(100.0, max(0.0, weighted_risk * 100.0)), 2)

        # Tek tip karar ve renk eşiği (<35 Güvenli, 35-64.99 Şüpheli, >=65 Yüksek Risk)
        if predicted_class == "benign" and risk_score < SAFE_MAX_RISK:
            risk_level = "Güvenli"
            is_safe = True
        elif risk_score < HIGH_RISK_THRESHOLD:
            risk_level = "Şüpheli"
            is_safe = False
        else:
            risk_level = "Yüksek Risk"
            is_safe = False

        if predicted_class != "benign" and not risk_factors:
            risk_factors.append(
                f"URL karakter dizilimi (TF-IDF n-gram örüntüsü) '{predicted_class}' sınıfı ile yüksek benzerlik gösteriyor."
            )

        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        return {
            "url": url,
            "predicted_class": predicted_class,
            "is_safe": is_safe,
            "risk_level": risk_level,
            "risk_score": risk_score,
            "confidence": confidence,
            "class_probabilities": class_probs,
            "risk_factors": risk_factors,
            "url_summary": url_summary,
            "latency_ms": latency_ms,
            "model_name": self.metadata.get("model_name", "XGBoost"),
            "reduction_method": self.metadata.get("reduction_method", "Original"),
            "served_by": SERVER_NODE,
        }


url_model_service = UrlModelService()