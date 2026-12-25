import json
import shutil
import time
from pathlib import Path

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    cohen_kappa_score,
    f1_score,
    matthews_corrcoef,
    roc_auc_score,
)
from sklearn.model_selection import StratifiedKFold
from xgboost import XGBClassifier

import config

# 1. Aşama Baseline + yumuşak regülarizasyon komşuluğu (5-Fold CV yalnızca X_train üzerinde!)
CANDIDATE_CONFIGS = [
    {
        "name": "Stage1_Baseline (d=8, mcw=1, lr=0.10)",
        "is_baseline": True,
        "params": {
            "n_estimators": 200,
            "max_depth": 8,
            "min_child_weight": 1,
            "learning_rate": 0.10,
            "subsample": 0.80,
            "colsample_bytree": 0.80,
            "reg_alpha": 0.0,
            "reg_lambda": 1.0,
            "gamma": 0.0,
        },
    },
    {
        "name": "Soft_1 (d=8, mcw=3, lr=0.06, n=350)",
        "is_baseline": False,
        "params": {
            "n_estimators": 350,
            "max_depth": 8,
            "min_child_weight": 3,
            "learning_rate": 0.06,
            "subsample": 0.80,
            "colsample_bytree": 0.65,
            "reg_alpha": 0.3,
            "reg_lambda": 2.5,
            "gamma": 0.05,
        },
    },
    {
        "name": "Soft_2 (d=8, mcw=2, lr=0.06, n=400)",
        "is_baseline": False,
        "params": {
            "n_estimators": 400,
            "max_depth": 8,
            "min_child_weight": 2,
            "learning_rate": 0.06,
            "subsample": 0.80,
            "colsample_bytree": 0.65,
            "reg_alpha": 0.2,
            "reg_lambda": 2.0,
            "gamma": 0.03,
        },
    },
    {
        "name": "Soft_3 (d=8, mcw=3, lr=0.05, n=450)",
        "is_baseline": False,
        "params": {
            "n_estimators": 450,
            "max_depth": 8,
            "min_child_weight": 3,
            "learning_rate": 0.05,
            "subsample": 0.80,
            "colsample_bytree": 0.60,
            "reg_alpha": 0.5,
            "reg_lambda": 3.0,
            "gamma": 0.05,
        },
    },
    {
        "name": "Soft_4 (d=8, mcw=2, lr=0.05, n=500)",
        "is_baseline": False,
        "params": {
            "n_estimators": 500,
            "max_depth": 8,
            "min_child_weight": 2,
            "learning_rate": 0.05,
            "subsample": 0.80,
            "colsample_bytree": 0.60,
            "reg_alpha": 0.3,
            "reg_lambda": 2.5,
            "gamma": 0.03,
        },
    },
    {
        "name": "Soft_5 (d=9, mcw=3, lr=0.05, n=400)",
        "is_baseline": False,
        "params": {
            "n_estimators": 400,
            "max_depth": 9,
            "min_child_weight": 3,
            "learning_rate": 0.05,
            "subsample": 0.80,
            "colsample_bytree": 0.60,
            "reg_alpha": 0.5,
            "reg_lambda": 3.0,
            "gamma": 0.05,
        },
    },
    {
        "name": "Soft_6 (d=9, mcw=2, lr=0.06, n=350)",
        "is_baseline": False,
        "params": {
            "n_estimators": 350,
            "max_depth": 9,
            "min_child_weight": 2,
            "learning_rate": 0.06,
            "subsample": 0.80,
            "colsample_bytree": 0.65,
            "reg_alpha": 0.3,
            "reg_lambda": 2.5,
            "gamma": 0.04,
        },
    },
]


def _build_xgb(params: dict) -> XGBClassifier:
    return XGBClassifier(
        **params,
        objective="multi:softprob",
        eval_metric="mlogloss",
        tree_method="hist",
        random_state=config.RANDOM_STATE,
        n_jobs=-1,
    )


def _evaluate_model(model, X_tr, y_tr, X_te, y_te) -> dict:
    tr_pred = model.predict(X_tr)
    te_pred = model.predict(X_te)
    te_probs = model.predict_proba(X_te)

    tr_f1 = float(f1_score(y_tr, tr_pred, average="macro"))
    te_f1 = float(f1_score(y_te, te_pred, average="macro"))
    te_acc = float(accuracy_score(y_te, te_pred))
    te_mcc = float(matthews_corrcoef(y_te, te_pred))
    te_kappa = float(cohen_kappa_score(y_te, te_pred))
    te_auc = float(roc_auc_score(y_te, te_probs, multi_class="ovr", average="macro"))

    return {
        "train_acc": round(float(accuracy_score(y_tr, tr_pred)), 4),
        "train_f1_macro": round(tr_f1, 4),
        "test_acc": round(te_acc, 4),
        "test_f1_macro": round(te_f1, 4),
        "generalization_gap_pct": round((tr_f1 - te_f1) * 100.0, 2),
        "mcc": round(te_mcc, 4),
        "cohen_kappa": round(te_kappa, 4),
        "roc_auc_macro": round(te_auc, 4),
    }


def _plot_tuning_comparison(df_cv: pd.DataFrame, save_path: Path):
    labels = [n.split(" ")[0] for n in df_cv["config_name"]]
    x = np.arange(len(labels))
    width = 0.36

    fig, ax = plt.subplots(figsize=(10.5, 5.2))
    ax.bar(x - width / 2, df_cv["cv_train_f1_mean"], width, label="5-Fold CV Eğitim F1", color="#94A3B8")
    ax.bar(x + width / 2, df_cv["cv_val_f1_mean"], width, label="5-Fold CV Doğrulama F1", color="#0F766E")

    for i, row in df_cv.iterrows():
        top_y = max(row["cv_train_f1_mean"], row["cv_val_f1_mean"])
        ax.text(
            i,
            top_y + 0.008,
            f"Val: {row['cv_val_f1_mean']:.4f}\nFark: {row['cv_gap_pct']:.1f}p",
            ha="center",
            fontsize=8.2,
            fontweight="bold",
            color="#991B1B" if row["cv_gap_pct"] > 8.5 else "#065F46",
        )

    ax.set_ylabel("F1-Macro Skoru")
    ax.set_title("2. Aşama: XGBoost Yumuşak Regülarizasyon 5-Katlı CV ve Aşırı Uyum Analizi")
    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=15, ha="right")
    ax.set_ylim(0.80, 1.03)
    ax.grid(axis="y", alpha=0.25)
    ax.legend(loc="lower right")
    plt.tight_layout()
    plt.savefig(save_path, dpi=300)
    plt.close()


def run_stage2_tuning():
    config.ensure_directories()
    print("=" * 76)
    print("[2. AŞAMA] XGBoost (Original) — Yumuşak Regülarizasyon 5-Fold Stratified CV")
    print("=" * 76)

    X_train = np.load(config.PREPROCESSED_DIR / "X_train_original.npy")
    y_train = np.load(config.PREPROCESSED_DIR / "y_train.npy")
    X_test = np.load(config.PREPROCESSED_DIR / "X_test_original.npy")
    y_test = np.load(config.PREPROCESSED_DIR / "y_test.npy")
    label_encoder = joblib.load(config.PREPROCESSED_DIR / "label_encoder.joblib")

    print(f"Eğitim matrisi (CV alanı): {X_train.shape} | Kilitli Test matrisi: {X_test.shape}\n")

    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=config.RANDOM_STATE)
    cv_rows = []

    for idx, cfg in enumerate(CANDIDATE_CONFIGS, start=1):
        t0 = time.perf_counter()
        fold_tr_f1, fold_va_f1 = [], []

        for tr_idx, va_idx in skf.split(X_train, y_train):
            model = _build_xgb(cfg["params"])
            model.fit(X_train[tr_idx], y_train[tr_idx])
            tr_pred = model.predict(X_train[tr_idx])
            va_pred = model.predict(X_train[va_idx])
            fold_tr_f1.append(f1_score(y_train[tr_idx], tr_pred, average="macro"))
            fold_va_f1.append(f1_score(y_train[va_idx], va_pred, average="macro"))

        mean_tr = float(np.mean(fold_tr_f1))
        mean_va = float(np.mean(fold_va_f1))
        std_va = float(np.std(fold_va_f1))
        gap_pct = (mean_tr - mean_va) * 100.0
        elapsed = time.perf_counter() - t0

        cv_rows.append({
            "config_name": cfg["name"],
            "is_baseline": cfg["is_baseline"],
            "cv_train_f1_mean": round(mean_tr, 4),
            "cv_val_f1_mean": round(mean_va, 4),
            "cv_val_f1_std": round(std_va, 4),
            "cv_gap_pct": round(gap_pct, 2),
            "cv_time_sec": round(elapsed, 2),
            "params_json": json.dumps(cfg["params"]),
        })
        print(
            f"[{idx}/{len(CANDIDATE_CONFIGS)}] {cfg['name']:38s} | "
            f"CV Train F1: {mean_tr:.4f} | CV Val F1: {mean_va:.4f} (±{std_va:.4f}) | "
            f"Boşluk: {gap_pct:5.2f}p | {elapsed:.1f} sn"
        )

    df_cv = pd.DataFrame(cv_rows)
    cv_csv_path = config.COMPARISON_DIR / "stage2_xgboost_cv_tuning.csv"
    df_cv.to_csv(cv_csv_path, index=False, encoding="utf-8")
    _plot_tuning_comparison(df_cv, config.COMPARISON_DIR / "08_stage2_overfitting_reduction.png")

    # Seçim kuralı: yalnızca 5-Fold CV doğrulama F1-Macro (eşitlikte daha küçük genelleme boşluğu)
    best_row = df_cv.sort_values(by=["cv_val_f1_mean", "cv_gap_pct"], ascending=[False, True]).iloc[0]
    baseline_row = df_cv[df_cv["is_baseline"]].iloc[0]
    best_cfg = next(c for c in CANDIDATE_CONFIGS if c["name"] == best_row["config_name"])
    baseline_cfg = CANDIDATE_CONFIGS[0]

    beat_baseline = not bool(best_row["is_baseline"])
    cv_gain = (float(best_row["cv_val_f1_mean"]) - float(baseline_row["cv_val_f1_mean"])) * 100.0
    gap_delta = float(best_row["cv_gap_pct"]) - float(baseline_row["cv_gap_pct"])

    print("\n" + "-" * 76)
    print(f"5-Fold CV Kazananı  : {best_cfg['name']}")
    print(f"CV Val F1 Değişimi  : {baseline_row['cv_val_f1_mean']:.4f} -> {best_row['cv_val_f1_mean']:.4f} ({cv_gain:+.2f}p)")
    print(f"CV Boşluk Değişimi  : {baseline_row['cv_gap_pct']:.2f}p -> {best_row['cv_gap_pct']:.2f}p ({gap_delta:+.2f}p)")
    print("Seçilen model tüm eğitim setiyle eğitilip kilitli test setinde TEK KEZ değerlendiriliyor...")
    print("-" * 76)

    # 1) Baseline nihai test metrikleri (kıyaslama tablosu için)
    t_b0 = time.perf_counter()
    baseline_model = _build_xgb(baseline_cfg["params"])
    baseline_model.fit(X_train, y_train)
    baseline_time = round(time.perf_counter() - t_b0, 2)
    baseline_metrics = _evaluate_model(baseline_model, X_train, y_train, X_test, y_test)

    # 2) CV Kazananı nihai eğitim ve test değerlendirmesi
    t_w0 = time.perf_counter()
    tuned_model = _build_xgb(best_cfg["params"])
    tuned_model.fit(X_train, y_train)
    tuned_time = round(time.perf_counter() - t_w0, 2)
    tuned_metrics = _evaluate_model(tuned_model, X_train, y_train, X_test, y_test)
    tuned_test_pred = tuned_model.predict(X_test)

    report_lines = [
        "2. AŞAMA — XGBOOST 5-KATLI ÇAPRAZ DOĞRULAMA (CV) VE OVERFITTING KONTROL RAPORU",
        "=" * 78,
        f"Seçilen Konfigürasyon : {best_cfg['name']}",
        f"1. Aşamayı Geçti mi?  : {'EVET (2. Aşama Optimize Model)' if beat_baseline else 'HAYIR (1. Aşama Baseline Korundu)'}",
        f"Hiperparametreler     : {json.dumps(best_cfg['params'])}",
        f"5-Fold CV Val F1      : {baseline_row['cv_val_f1_mean']:.4f} -> {best_row['cv_val_f1_mean']:.4f} ± {best_row['cv_val_f1_std']:.4f}",
        "",
        "KARŞILAŞTIRMA (1. Aşama Baseline vs. 2. Aşama CV-Optimize — Kilitli Test Seti):",
        f"  Train F1-Macro      : {baseline_metrics['train_f1_macro']:.4f}  ->  {tuned_metrics['train_f1_macro']:.4f}",
        f"  Test  F1-Macro      : {baseline_metrics['test_f1_macro']:.4f}  ->  {tuned_metrics['test_f1_macro']:.4f}",
        f"  Test  Accuracy      : {baseline_metrics['test_acc']:.4f}  ->  {tuned_metrics['test_acc']:.4f}",
        f"  Genelleme Boşluğu   : {baseline_metrics['generalization_gap_pct']:.2f}p  ->  {tuned_metrics['generalization_gap_pct']:.2f}p",
        f"  MCC                 : {baseline_metrics['mcc']:.4f}  ->  {tuned_metrics['mcc']:.4f}",
        f"  Cohen's Kappa       : {baseline_metrics['cohen_kappa']:.4f}  ->  {tuned_metrics['cohen_kappa']:.4f}",
        f"  ROC-AUC (Macro)     : {baseline_metrics['roc_auc_macro']:.4f}  ->  {tuned_metrics['roc_auc_macro']:.4f}",
        f"  Eğitim Süresi       : {baseline_time:.2f} sn  ->  {tuned_time:.2f} sn",
        "",
        "SINIF BAZLI TEST RAPORU (Seçilen Nihai XGBoost):",
        classification_report(y_test, tuned_test_pred, target_names=label_encoder.classes_, digits=4),
    ]
    report_text = "\n".join(report_lines)
    report_path = config.COMPARISON_DIR / "stage2_tuning_report.txt"
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report_text)
    print("\n" + report_text)

    # Deploy paketini güncelle
    meta_path = config.BEST_MODEL_DIR / "model_metadata.json"
    if meta_path.exists():
        with open(meta_path, "r", encoding="utf-8") as f:
            metadata = json.load(f)
    else:
        metadata = {}

    metadata.update({
        "model_name": "XGBoost",
        "reduction_method": "Original",
        "n_features_used": int(X_train.shape[1]),
        "has_reducer": False,
        "accuracy": tuned_metrics["test_acc"],
        "f1_macro": tuned_metrics["test_f1_macro"],
        "mcc": tuned_metrics["mcc"],
        "cohen_kappa": tuned_metrics["cohen_kappa"],
        "roc_auc_macro": tuned_metrics["roc_auc_macro"],
        "train_time_sec": tuned_time,
        "stage2_cv_tuned": beat_baseline,
        "stage2_config_name": best_cfg["name"],
        "stage2_best_params": best_cfg["params"],
        "stage2_cv_f1_macro": float(best_row["cv_val_f1_mean"]),
        "stage2_train_f1_macro": tuned_metrics["train_f1_macro"],
        "stage2_generalization_gap_pct": tuned_metrics["generalization_gap_pct"],
    })
    if isinstance(metadata.get("metrics"), dict):
        metadata["metrics"].update({
            "accuracy": tuned_metrics["test_acc"],
            "f1_macro": tuned_metrics["test_f1_macro"],
            "mcc": tuned_metrics["mcc"],
            "cohen_kappa": tuned_metrics["cohen_kappa"],
            "roc_auc_macro": tuned_metrics["roc_auc_macro"],
        })

    joblib.dump(tuned_model, config.BEST_MODEL_DIR / "best_model.joblib")
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2, ensure_ascii=False)

    # Backend artifacts klasörünü eksiksiz senkronize et
    for item in config.BEST_MODEL_DIR.iterdir():
        if item.is_file():
            shutil.copy2(item, config.BACKEND_ARTIFACTS_DIR / item.name)
    for src_file in ["feature_extractor.py", "autoencoder.py"]:
        src_path = config.ML_DIR / src_file
        if src_path.exists():
            shutil.copy2(src_path, config.BACKEND_ARTIFACTS_DIR / src_file)

    print(f"[2. AŞAMA] Nihai model kaydedildi ve senkronize edildi: {config.BACKEND_ARTIFACTS_DIR}")
    print(f"[2. AŞAMA] Grafik: {config.COMPARISON_DIR / '08_stage2_overfitting_reduction.png'}")
    print("=" * 76)


if __name__ == "__main__":
    run_stage2_tuning()