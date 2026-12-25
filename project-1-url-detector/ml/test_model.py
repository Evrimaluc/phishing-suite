import json
import sys
from pathlib import Path
import joblib
import numpy as np
from sklearn.metrics import accuracy_score, classification_report, f1_score

BASE_DIR = Path(__file__).resolve().parent
ARTIFACTS_DIR = BASE_DIR.parent / "backend" / "artifacts"
sys.path.insert(0, str(ARTIFACTS_DIR))

from feature_extractor import (  # noqa: E402
    LEXICAL_FEATURE_NAMES,
    canonicalize_url,
    extract_single_url_features,
)

CLASS_WEIGHTS = {
    "benign": 0.00,
    "defacement": 0.70,
    "phishing": 0.90,
    "malware": 1.00,
}

TEST_URLS = [
    ("benign", "https://www.turkiye.gov.tr"),
    ("benign", "turkiye.gov.tr"),
    ("benign", "https://gazi.edu.tr"),
    ("benign", "https://www.google.com"),
    ("benign", "https://github.com/Evrimaluc"),
    ("benign", "https://en.wikipedia.org/wiki/Machine_learning"),
    ("phishing", "http://paypal-secure-login.verify-account-update.com/webscr?cmd=login"),
    ("phishing", "https://apple-id-verify.account-security-check.com/login"),
    ("malware", "http://192.168.1.45/wp-content/admin/update.exe"),
    ("defacement", "http://www.example-old-site.com/index.php?option=com_content&view=article&id=45"),
]


def main():
    # 1) Veri birleştirme ve ön işleme özeti
    prep_path = BASE_DIR / "outputs" / "preprocessed" / "preprocessing_summary.json"
    if prep_path.exists():
        with open(prep_path, encoding="utf-8") as f:
            prep = json.load(f)
        print("=== 1. VERI SETI & ON ISLEME DOGRULAMA ===")
        print("Kaynaklar          :", prep.get("dataset_sources"))
        print("Curated havuz      :", prep.get("curated_pool_rows"))
        print("Orneklenen / Train / Test:", prep.get("sampled_rows"), "/", prep.get("train_rows"), "/", prep.get("test_rows"))
        print("Lexical + TF-IDF   :", prep.get("lexical_feature_count"), "+", prep.get("tfidf_feature_count"), "=", prep.get("total_original_features"))

    with open(ARTIFACTS_DIR / "model_metadata.json", encoding="utf-8") as f:
        meta = json.load(f)

    tfidf = joblib.load(ARTIFACTS_DIR / "tfidf.joblib")
    scaler = joblib.load(ARTIFACTS_DIR / "scaler.joblib")
    le = joblib.load(ARTIFACTS_DIR / "label_encoder.joblib")
    model = joblib.load(ARTIFACTS_DIR / "best_model.joblib")
    red = joblib.load(ARTIFACTS_DIR / "reducer.joblib") if meta.get("has_reducer") else None

    m_name = meta.get("model_name")
    m_red = meta.get("reduction_method", "Original")
    rep = m_red.lower()

    X_tr = np.load(BASE_DIR / "outputs" / "preprocessed" / f"X_train_{rep}.npy")
    y_tr = np.load(BASE_DIR / "outputs" / "preprocessed" / "y_train.npy")
    X_te = np.load(BASE_DIR / "outputs" / "preprocessed" / f"X_test_{rep}.npy")
    y_te = np.load(BASE_DIR / "outputs" / "preprocessed" / "y_test.npy")

    tr_pred = model.predict(X_tr)
    te_pred = model.predict(X_te)

    tr_f1 = f1_score(y_tr, tr_pred, average="macro")
    te_f1 = f1_score(y_te, te_pred, average="macro")

    print(f"\n=== 2. OVERFITTING KONTROLU ({m_name} / {m_red}) ===")
    print(f"Train Acc: {accuracy_score(y_tr, tr_pred):.4f} | Train F1: {tr_f1:.4f}")
    print(f"Test  Acc: {accuracy_score(y_te, te_pred):.4f} | Test  F1: {te_f1:.4f}")
    print(f"Genelleme Boslugu: {(tr_f1 - te_f1) * 100:.2f} puan")

    print("\n=== 3. SINIF BAZLI TEST RAPORU ===")
    print(classification_report(y_te, te_pred, target_names=le.classes_, digits=4))

    bare_path = BASE_DIR / "outputs" / "preprocessed" / "bare_test.npy"
    if bare_path.exists():
        bare_mask = np.load(bare_path)
        print("=== 4. KOK ALAN ADI vs YOLLU URL DOGRULUGU ===")
        print(f"Sadece kok alan adi (n={int(bare_mask.sum()):4d}) Acc: {accuracy_score(y_te[bare_mask], te_pred[bare_mask]):.4f}")
        print(f"Yollu URL           (n={int((~bare_mask).sum()):4d}) Acc: {accuracy_score(y_te[~bare_mask], te_pred[~bare_mask]):.4f}")

    if hasattr(model, "feature_importances_") and rep == "original":
        feat_names = list(LEXICAL_FEATURE_NAMES) + [f"tfidf:{t}" for t in tfidf.get_feature_names_out()]
        imps = model.feature_importances_
        top_idx = np.argsort(imps)[::-1][:10]
        print("\n=== 5. EN ONEMLI 10 OZNITELIK ===")
        for i in top_idx:
            print(f"  {feat_names[i]:28s} : {imps[i]:.4f}")

    print("\n=== 6. 10 GERCEK URL TAHMIN TESTI ===")
    correct = 0
    classes = le.classes_.tolist()
    for expected, url in TEST_URLS:
        lex, _, _ = extract_single_url_features(url)
        x = np.hstack([
            np.asarray([lex], dtype=np.float32),
            tfidf.transform([canonicalize_url(url)]).toarray().astype(np.float32),
        ])
        x_sc = scaler.transform(x)
        x_fin = red.transform(x_sc) if red is not None else x_sc
        probs = model.predict_proba(x_fin)[0]
        pred = classes[int(np.argmax(probs))]
        risk = sum(CLASS_WEIGHTS.get(c, 0.85) * float(p) for c, p in zip(classes, probs)) * 100
        ok = "OK" if pred == expected else f"HATA (beklenen: {expected})"
        if pred == expected:
            correct += 1
        print(f"[{ok:23s}] {pred:10s} | Guven: %{max(probs)*100:5.1f} | Risk: {risk:5.1f}/100 | {url}")
    print(f"\nGercek URL Basarisi: {correct} / {len(TEST_URLS)}")


if __name__ == "__main__":
    main()