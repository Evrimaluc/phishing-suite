import json
import sys

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.optimize import minimize_scalar
from sklearn.base import clone
from sklearn.calibration import calibration_curve
from sklearn.metrics import brier_score_loss, f1_score, fbeta_score, log_loss, roc_auc_score
from sklearn.model_selection import StratifiedKFold

import config

sys.path.insert(0, str(config.BACKEND_ARTIFACTS_DIR))
from email_extractor import (  # noqa: E402
    clean_text_for_tfidf,
    combine_subject_body,
    extract_single_email_features,
)


def extract_binary_logits(model, X: np.ndarray, pos_idx: int = 1) -> np.ndarray:
    if hasattr(model, "coefs_"):
        a = np.asarray(X, dtype=np.float64)
        for W, b in zip(model.coefs_[:-1], model.intercepts_[:-1]):
            a = np.maximum(0.0, a @ W + b)
        z = a @ model.coefs_[-1] + model.intercepts_[-1]
        return z.ravel()

    proba = np.clip(model.predict_proba(X)[:, pos_idx], 1e-6, 1.0 - 1e-6)
    return np.log(proba / (1.0 - proba))


def sigmoid(z: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-np.clip(z, -60.0, 60.0)))


def calibrated_proba_from_logits(logits: np.ndarray, temperature: float, logit_cap: float) -> np.ndarray:
    bounded_z = logit_cap * np.tanh(logits / logit_cap)
    return sigmoid(bounded_z / temperature)


def compute_ece(y_true: np.ndarray, y_prob: np.ndarray, n_bins: int = 10) -> float:
    bins = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    n = len(y_true)
    for lo, hi in zip(bins[:-1], bins[1:]):
        mask = (y_prob >= lo) & (y_prob <= hi if hi == 1.0 else y_prob < hi)
        if np.any(mask):
            ece += (np.sum(mask) / n) * abs(np.mean(y_true[mask]) - np.mean(y_prob[mask]))
    return float(ece)


def main():
    meta_path_best = config.BEST_MODEL_DIR / "model_metadata.json"
    meta_path_art = config.BACKEND_ARTIFACTS_DIR / "model_metadata.json"
    with open(meta_path_art, "r", encoding="utf-8") as f:
        meta = json.load(f)

    method_key = meta["reduction_method"].lower()
    X_tr = np.load(config.PREPROCESSED_DIR / f"X_train_{method_key}.npy")
    X_te = np.load(config.PREPROCESSED_DIR / f"X_test_{method_key}.npy")
    y_train = np.load(config.PREPROCESSED_DIR / "y_train.npy")
    y_test = np.load(config.PREPROCESSED_DIR / "y_test.npy")

    le = joblib.load(config.BACKEND_ARTIFACTS_DIR / "label_encoder.joblib")
    classes = list(le.classes_)
    pos_idx = classes.index("phishing") if "phishing" in classes else 1
    clf = joblib.load(config.BACKEND_ARTIFACTS_DIR / "best_model.joblib")

    # 1) 3-Fold OOF ham logitleri topla (sıfır veri sızıntısı)
    print(
        f"[KALİBRASYON] {meta['model_name']} ({meta['reduction_method']}) için 3-Fold OOF logitleri hesaplanıyor...",
        flush=True,
    )
    cv = StratifiedKFold(n_splits=3, shuffle=True, random_state=config.RANDOM_STATE)
    oof_logits = np.zeros(len(y_train), dtype=np.float64)
    for tr_idx, val_idx in cv.split(X_tr, y_train):
        fold_clf = clone(clf)
        fold_clf.fit(X_tr[tr_idx], y_train[tr_idx])
        oof_logits[val_idx] = extract_binary_logits(fold_clf, X_tr[val_idx], pos_idx)

    logit_cap = float(round(np.percentile(np.abs(oof_logits), 98), 4))

    # 2) OOF Log-Loss'u minimize eden sıcaklık T* değerini bul
    res = minimize_scalar(
        lambda T: log_loss(y_train, calibrated_proba_from_logits(oof_logits, T, logit_cap), labels=[0, 1]),
        bounds=(0.8, 15.0),
        method="bounded",
    )
    temperature = float(round(res.x, 4))

    # 3) Kalibre edilmiş OOF olasılıkları üzerinde F_0.5 karar eşiğini yeniden hesapla
    oof_cal_probs = calibrated_proba_from_logits(oof_logits, temperature, logit_cap)
    best_t, best_fbeta = 0.50, -1.0
    for t in np.round(np.arange(0.50, 0.85, 0.01), 2):
        preds = (oof_cal_probs >= t).astype(int)
        rec = np.sum((preds == 1) & (y_train == 1)) / max(np.sum(y_train == 1), 1)
        if rec < config.MIN_RECALL_FOR_CALIBRATION:
            continue
        fb = float(fbeta_score(y_train, preds, beta=config.CALIBRATION_BETA, zero_division=0))
        if fb > best_fbeta:
            best_fbeta = fb
            best_t = float(t)

    # 4) Bağımsız Test Seti Öncesi / Sonrası Karşılaştırması
    test_logits = extract_binary_logits(clf, X_te, pos_idx)
    raw_test_probs = sigmoid(test_logits)
    cal_test_probs = calibrated_proba_from_logits(test_logits, temperature, logit_cap)

    raw_nll = log_loss(y_test, raw_test_probs)
    cal_nll = log_loss(y_test, cal_test_probs)
    raw_brier = brier_score_loss(y_test, raw_test_probs)
    cal_brier = brier_score_loss(y_test, cal_test_probs)
    raw_ece = compute_ece(y_test, raw_test_probs)
    cal_ece = compute_ece(y_test, cal_test_probs)
    raw_auc = roc_auc_score(y_test, raw_test_probs)
    cal_auc = roc_auc_score(y_test, cal_test_probs)

    print("\n" + "=" * 72)
    print(f"TEMPERATURE SCALING SONUÇLARI (T* = {temperature:.4f} | Logit Cap = {logit_cap:.4f})")
    print("=" * 72)
    print(f"{f'Metrik (Test n={len(y_test):,})':<28} | {'Kalibrasyon Öncesi':>18} | {'Kalibrasyon Sonrası':>18}")
    print("-" * 72)
    print(f"{'Log-Loss (NLL) ↓':<28} | {raw_nll:>18.4f} | {cal_nll:>18.4f}")
    print(f"{'Brier Score ↓':<28} | {raw_brier:>18.4f} | {cal_brier:>18.4f}")
    print(f"{'ECE (Kalibrasyon Hatası) ↓':<28} | {raw_ece:>18.4f} | {cal_ece:>18.4f}")
    print(f"{'ROC-AUC (Korunmalı)':<28} | {raw_auc:>18.4f} | {cal_auc:>18.4f}")
    print(f"{'Kalibre F1-Macro (@t={:.2f})'.format(best_t):<28} | {f1_score(y_test, raw_test_probs >= 0.5, average='macro'):>18.4f} | {f1_score(y_test, cal_test_probs >= best_t, average='macro'):>18.4f}")
    print("=" * 72)

    frac_raw, mean_raw = calibration_curve(y_test, raw_test_probs, n_bins=10, strategy="uniform")
    frac_cal, mean_cal = calibration_curve(y_test, cal_test_probs, n_bins=10, strategy="uniform")

    fig, ax = plt.subplots(figsize=(7.5, 5.5))
    ax.plot([0, 1], [0, 1], "k--", lw=1.2, label="Mükemmel Kalibrasyon")
    ax.plot(mean_raw, frac_raw, "o-", color="#DC2626", lw=2, label=f"Ham Model (ECE={raw_ece:.4f}, NLL={raw_nll:.4f})")
    ax.plot(mean_cal, frac_cal, "s-", color="#0D9488", lw=2.2, label=f"Temperature Scaled (T={temperature:.2f}, ECE={cal_ece:.4f}, NLL={cal_nll:.4f})")
    ax.set_title(f"Olasılık Kalibrasyonu — {meta['model_name']} ({meta['reduction_method']})")
    ax.set_xlabel("Tahmin Edilen Ortalama Olasılık")
    ax.set_ylabel("Gerçek Pozitif Oranı")
    ax.legend(loc="lower right")
    ax.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig(config.COMPARISON_DIR / "08_probability_calibration_reliability.png", dpi=300)
    plt.close()

    # 5) 4 Örnek Üzerinde Hızlı Kontrol
    tfidf = joblib.load(config.BACKEND_ARTIFACTS_DIR / "tfidf.joblib")
    scaler = joblib.load(config.BACKEND_ARTIFACTS_DIR / "scaler.joblib")
    reducer_path = config.BACKEND_ARTIFACTS_DIR / "reducer.joblib"
    reducer = joblib.load(reducer_path) if (meta.get("has_reducer") and reducer_path.exists()) else None

    samples = [
        ("Güvenli (EN)", "Quick sync tomorrow at 10:30", "Hi Deniz, can we move our architecture review to 10:30 AM tomorrow? I updated the slides in our shared folder. Let me know if that works for you. Best, Mert"),
        ("Uçuş Onayı (EN)", "Flight Confirmation: Ankara (ESB) to Izmir (ADB) — Jan 18", "Thank you for booking with Anatolian Airlines. Your departure is scheduled for January 18 at 09:45 from Terminal A. Online check-in opens 24 hours prior to departure and cabin baggage allowance is 8 kg. Have a pleasant flight."),
        ("Phishing (EN)", "URGENT: Your Bank Account Has Been Suspended!", "Dear Valued Customer, we detected unauthorized login attempts on your online banking account. Your access will be permanently locked within 24 hours unless you verify your password and card PIN immediately. Click here to restore access: http://192.168.84.21/secure-bank/verify-login"),
        ("Kısa Spear Phish", "Urgent wire transfer needed before 4 PM", "Hi, I am currently in a board meeting and cannot take calls. Please process an urgent $14,500 wire transfer to our new vendor account right away and confirm once sent."),
    ]
    print("\nÖRNEK E-POSTALARDA OLASILIK DEĞİŞİMİ:")
    for name, s, b in samples:
        txt = combine_subject_body(s, b)
        ml_vec, _, _ = extract_single_email_features(txt)
        X_s = np.asarray([ml_vec], dtype=np.float32)
        X_t = tfidf.transform([clean_text_for_tfidf(txt)]).toarray().astype(np.float32)
        X_sc = scaler.transform(np.hstack([X_s, X_t]).astype(np.float32))
        X_f = reducer.transform(X_sc) if reducer is not None else X_sc
        z = extract_binary_logits(clf, X_f, pos_idx)
        p_raw = float(sigmoid(z)[0]) * 100.0
        p_cal = float(calibrated_proba_from_logits(z, temperature, logit_cap)[0]) * 100.0
        print(f"  - {name:<18}: Ham %{p_raw:6.2f}  --->  Kalibre %{p_cal:5.2f}  (z={z[0]:+.2f})")

    # 6) model_metadata.json dosyalarını güncelle
    meta["decision_threshold"] = best_t
    meta["probability_calibration"] = {
        "method": "oof_temperature_scaling_with_tanh_logit_bound",
        "temperature": temperature,
        "logit_cap": logit_cap,
        "raw_test_log_loss": round(float(raw_nll), 4),
        "calibrated_test_log_loss": round(float(cal_nll), 4),
        "raw_test_brier": round(float(raw_brier), 4),
        "calibrated_test_brier": round(float(cal_brier), 4),
        "raw_test_ece": round(float(raw_ece), 4),
        "calibrated_test_ece": round(float(cal_ece), 4),
    }

    for p in [meta_path_best, meta_path_art]:
        with open(p, "w", encoding="utf-8") as f:
            json.dump(meta, f, indent=2, ensure_ascii=False)

    print(f"\n[OK] Güncellendi: {meta_path_art} (Yeni Eşik: {best_t:.2f}, T*={temperature:.2f})")


if __name__ == "__main__":
    main()