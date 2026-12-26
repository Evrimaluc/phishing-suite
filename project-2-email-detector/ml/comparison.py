import json
import shutil
import joblib
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns

from sklearn.base import clone
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    fbeta_score,
    precision_score,
    recall_score,
)
from sklearn.model_selection import StratifiedKFold, cross_val_predict

import config


def _collect_results(all_results=None) -> pd.DataFrame:
    if all_results:
        return pd.DataFrame(all_results)

    rows = []
    for metrics_file in config.MODELS_OUTPUT_DIR.glob("*/*/metrics.json"):
        with open(metrics_file, "r", encoding="utf-8") as f:
            rows.append(json.load(f))
    if not rows:
        raise RuntimeError("Hiç model metriği bulunamadı. Önce modelleri eğitin.")
    return pd.DataFrame(rows)


def _plot_heatmap(df: pd.DataFrame, metric: str, title: str, filename: str, fmt=".4f", cmap="YlGnBu"):
    pivot = df.pivot(index="model_name", columns="reduction_method", values=metric)
    pivot = pivot[[m for m in config.REDUCTION_METHODS if m in pivot.columns]]

    fig, ax = plt.subplots(figsize=(10.5, 6))
    sns.heatmap(pivot, annot=True, fmt=fmt, cmap=cmap, linewidths=0.5, ax=ax)
    ax.set_title(title)
    ax.set_xlabel("Boyut İndirgeme Yöntemi")
    ax.set_ylabel("Makine Öğrenmesi Algoritması")
    plt.tight_layout()
    plt.savefig(config.COMPARISON_DIR / filename, dpi=300)
    plt.close()
    return pivot


def _plot_grouped_bar(df: pd.DataFrame, metric: str, ylabel: str, title: str, filename: str):
    fig, ax = plt.subplots(figsize=(13, 6))
    sns.barplot(
        data=df,
        x="model_name",
        y=metric,
        hue="reduction_method",
        hue_order=config.REDUCTION_METHODS,
        palette="viridis",
        ax=ax,
    )
    ax.set_title(title)
    ax.set_xlabel("Algoritma")
    ax.set_ylabel(ylabel)
    ax.set_ylim(0, 1.05)
    ax.tick_params(axis="x", rotation=20)
    ax.grid(axis="y", alpha=0.3)
    ax.legend(title="Veri Temsili", bbox_to_anchor=(1.01, 1), loc="upper left")
    plt.tight_layout()
    plt.savefig(config.COMPARISON_DIR / filename, dpi=300)
    plt.close()


def _plot_f1_vs_train_time(df: pd.DataFrame):
    fig, ax = plt.subplots(figsize=(10.5, 6))
    sns.scatterplot(
        data=df,
        x="train_time_sec",
        y="f1_macro",
        hue="reduction_method",
        style="model_name",
        s=120,
        alpha=0.88,
        ax=ax,
    )
    ax.set_xscale("log")
    ax.set_title("E-posta Oltalama: Performans vs. Eğitim Süresi (F1-Macro vs. Log Süre)")
    ax.set_xlabel("Eğitim Süresi — Saniye (Logaritmik Ölçek)")
    ax.set_ylabel("F1-Macro Skoru")
    ax.grid(True, alpha=0.3)
    ax.legend(bbox_to_anchor=(1.02, 1), loc="upper left", fontsize=8)
    plt.tight_layout()
    plt.savefig(config.COMPARISON_DIR / "06_f1_vs_train_time.png", dpi=300)
    plt.close()


def _evaluate_at_threshold(y_true: np.ndarray, y_prob: np.ndarray, threshold: float) -> dict:
    y_pred = (y_prob >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred).ravel()
    return {
        "threshold": round(float(threshold), 2),
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "precision_phishing": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "sensitivity": round(float(tp / max(tp + fn, 1)), 4),
        "specificity": round(float(tn / max(tn + fp, 1)), 4),
        "f1_macro": round(float(f1_score(y_true, y_pred, average="macro", zero_division=0)), 4),
        "f_beta": round(float(fbeta_score(y_true, y_pred, beta=config.CALIBRATION_BETA, zero_division=0)), 4),
        "false_positives": int(fp),
        "false_negatives": int(fn),
    }


def calibrate_best_model_threshold(best_row: pd.Series) -> dict:
    """
    Sadece egitim seti uzerinde 3-fold Out-of-Fold (OOF) olasiliklarla
    False Positive'leri azaltan optimal karar esigini (F_0.5 maksimizasyonu,
    Recall >= MIN_RECALL_FOR_CALIBRATION kosuluyla) belirler.
    """
    method_key = best_row["reduction_method"].lower()
    clf = joblib.load(best_row["model_path"])

    if not hasattr(clf, "predict_proba"):
        return {
            "decision_threshold": 0.50,
            "method": "default_no_proba",
            "test_at_050": {},
            "test_at_calibrated": {},
        }

    print("[KALİBRASYON] En iyi model için 3-fold OOF karar eşiği kalibrasyonu yapılıyor...", flush=True)
    X_tr = np.load(config.PREPROCESSED_DIR / f"X_train_{method_key}.npy")
    X_te = np.load(config.PREPROCESSED_DIR / f"X_test_{method_key}.npy")
    y_train = np.load(config.PREPROCESSED_DIR / "y_train.npy")
    y_test = np.load(config.PREPROCESSED_DIR / "y_test.npy")

    cv = StratifiedKFold(n_splits=3, shuffle=True, random_state=config.RANDOM_STATE)
    oof_probs = cross_val_predict(
        clone(clf), X_tr, y_train, cv=cv, method="predict_proba", n_jobs=1
    )[:, 1]

    thresholds = np.round(np.arange(0.50, 0.86, 0.01), 2)
    oof_rows = [_evaluate_at_threshold(y_train, oof_probs, t) for t in thresholds]
    df_cal = pd.DataFrame(oof_rows)

    eligible = df_cal[df_cal["sensitivity"] >= config.MIN_RECALL_FOR_CALIBRATION]
    if len(eligible) == 0:
        eligible = df_cal
    best_cal_row = eligible.sort_values(
        by=["f_beta", "specificity", "f1_macro"], ascending=[False, False, False]
    ).iloc[0]
    best_t = float(best_cal_row["threshold"])

    # Test seti üzerinde 0.50 vs. kalibre eşik karşılaştırması
    test_probs = clf.predict_proba(X_te)[:, 1]
    test_050 = _evaluate_at_threshold(y_test, test_probs, 0.50)
    test_cal = _evaluate_at_threshold(y_test, test_probs, best_t)

    # Eşik hassasiyet tablosunu CSV olarak kaydet
    df_cal.to_csv(config.COMPARISON_DIR / "threshold_calibration_oof.csv", index=False, encoding="utf-8-sig")

    # Kalibrasyon grafiğini çiz
    fig, ax = plt.subplots(figsize=(9.5, 5.2))
    ax.plot(df_cal["threshold"], df_cal["precision_phishing"], label="Precision (Phishing)", lw=2, color="#0D9488")
    ax.plot(df_cal["threshold"], df_cal["specificity"], label="Specificity (Safe Koruma)", lw=2, color="#2563EB")
    ax.plot(df_cal["threshold"], df_cal["sensitivity"], label="Sensitivity (Phishing Yakalama)", lw=2, color="#DC2626")
    ax.plot(df_cal["threshold"], df_cal["f_beta"], label=f"F_{config.CALIBRATION_BETA} (Kalibrasyon Hedefi)", lw=2.2, linestyle="--", color="#D97706")
    ax.axvline(best_t, color="#111827", linestyle=":", lw=1.8, label=f"Seçilen Eşik: {best_t:.2f}")
    ax.set_title(f"{best_row['model_name']} ({best_row['reduction_method']}) — OOF Karar Eşiği Kalibrasyonu")
    ax.set_xlabel("Karar Eşiği (Threshold)")
    ax.set_ylabel("Skor")
    ax.set_ylim(0.85, 1.01)
    ax.grid(True, alpha=0.3)
    ax.legend(loc="lower left")
    plt.tight_layout()
    plt.savefig(config.COMPARISON_DIR / "07_threshold_calibration.png", dpi=300)
    plt.close()

    print(
        f"  -> Seçilen Optimal Eşik: {best_t:.2f} | Test FP: {test_050['false_positives']} -> {test_cal['false_positives']} "
        f"| Specificity: {test_050['specificity']:.4f} -> {test_cal['specificity']:.4f} "
        f"| Sensitivity: {test_050['sensitivity']:.4f} -> {test_cal['sensitivity']:.4f}",
        flush=True,
    )

    return {
        "decision_threshold": best_t,
        "method": f"3fold_oof_f{config.CALIBRATION_BETA}_min_recall_{config.MIN_RECALL_FOR_CALIBRATION}",
        "test_at_050": test_050,
        "test_at_calibrated": test_cal,
    }


def export_best_model_bundle(best_row: pd.Series, calibration_info: dict):
    reduction = best_row["reduction_method"]
    targets = [config.BEST_MODEL_DIR, config.BACKEND_ARTIFACTS_DIR]

    for target_dir in targets:
        target_dir.mkdir(parents=True, exist_ok=True)
        for old_file in target_dir.glob("*"):
            if old_file.is_file():
                old_file.unlink()

    files_to_copy = [
        (config.PREPROCESSED_DIR / "tfidf.joblib", "tfidf.joblib"),
        (config.PREPROCESSED_DIR / "scaler.joblib", "scaler.joblib"),
        (config.PREPROCESSED_DIR / "label_encoder.joblib", "label_encoder.joblib"),
        (best_row["model_path"], "best_model.joblib"),
        (config.ML_DIR / "email_extractor.py", "email_extractor.py"),
        (config.ML_DIR / "autoencoder.py", "autoencoder.py"),
    ]

    has_reducer = reduction != "Original"
    if has_reducer:
        reducer_src = config.PREPROCESSED_DIR / f"reducer_{reduction.lower()}.joblib"
        files_to_copy.append((reducer_src, "reducer.joblib"))

    with open(config.PREPROCESSED_DIR / "preprocessing_summary.json", "r", encoding="utf-8") as f:
        prep_meta = json.load(f)

    metadata = {
        "project": "email-phishing-detector",
        "strategy": prep_meta.get("strategy", "Strategy_B"),
        "model_name": best_row["model_name"],
        "model_slug": best_row["model_slug"],
        "reduction_method": reduction,
        "has_reducer": has_reducer,
        "n_features_used": int(best_row["n_features"]),
        "original_features": int(prep_meta["total_original_features"]),
        "reduction_pct": float(best_row["reduction_pct"]),
        "classes": prep_meta["classes"],
        "decision_threshold": float(calibration_info["decision_threshold"]),
        "calibration_method": calibration_info["method"],
        "metrics": {
            "accuracy": float(best_row["accuracy"]),
            "precision_macro": float(best_row["precision_macro"]),
            "recall_macro": float(best_row["recall_macro"]),
            "sensitivity": float(best_row["sensitivity"]),
            "specificity": float(best_row["specificity"]),
            "f1_macro": float(best_row["f1_macro"]),
            "f1_weighted": float(best_row["f1_weighted"]),
            "overfit_gap": float(best_row["overfit_gap"]),
            "roc_auc": float(best_row["roc_auc"]) if pd.notna(best_row["roc_auc"]) else None,
            "train_time_sec": float(best_row["train_time_sec"]),
            "infer_ms_per_sample": float(best_row["infer_ms_per_sample"]),
        },
        "calibrated_test_metrics": calibration_info.get("test_at_calibrated", {}),
    }

    for target_dir in targets:
        for src, dst_name in files_to_copy:
            shutil.copy2(src, target_dir / dst_name)
        with open(target_dir / "model_metadata.json", "w", encoding="utf-8") as f:
            json.dump(metadata, f, indent=2, ensure_ascii=False)

    return metadata


def run_comparison(all_results=None):
    config.ensure_directories()
    print("=" * 70, flush=True)
    print("[KARŞILAŞTIRMA] 40 deney birleştiriliyor ve analiz ediliyor...", flush=True)
    print("=" * 70, flush=True)

    df = _collect_results(all_results)
    df_sorted = df.sort_values(
        by=["f1_macro", "roc_auc", "accuracy", "train_time_sec"],
        ascending=[False, False, False, True],
    ).reset_index(drop=True)

    df_sorted.to_csv(config.COMPARISON_DIR / "all_models_comparison.csv", index=False, encoding="utf-8-sig")

    reduction_summary = (
        df.groupby("reduction_method", as_index=False)
        .agg(
            n_features=("n_features", "first"),
            reduction_pct=("reduction_pct", "first"),
            mean_f1=("f1_macro", "mean"),
            max_f1=("f1_macro", "max"),
            mean_accuracy=("accuracy", "mean"),
            mean_train_time_sec=("train_time_sec", "mean"),
        )
        .round(4)
    )

    piv_f1 = _plot_heatmap(df, "f1_macro", "E-posta F1-Macro Karşılaştırması (Algoritma × Boyut İndirgeme)", "01_heatmap_f1_macro.png")
    piv_acc = _plot_heatmap(df, "accuracy", "E-posta Accuracy Karşılaştırması", "02_heatmap_accuracy.png")
    piv_auc = _plot_heatmap(df, "roc_auc", "E-posta ROC-AUC Karşılaştırması", "03_heatmap_roc_auc.png")
    piv_time = _plot_heatmap(df, "train_time_sec", "E-posta Eğitim Süresi (sn) Karşılaştırması", "04_heatmap_train_time.png", fmt=".2f", cmap="OrRd")

    _plot_grouped_bar(df, "f1_macro", "F1-Macro Skoru", "Algoritmalara Göre F1-Macro Karşılaştırması", "05_grouped_bar_f1.png")
    _plot_f1_vs_train_time(df)

    best_overall = df_sorted.iloc[0]
    best_reduced = df_sorted[df_sorted["reduction_method"] != "Original"].iloc[0]

    # Karar eşiği kalibrasyonu (OOF — sızıntısız)
    calibration_info = calibrate_best_model_threshold(best_overall)

    with pd.ExcelWriter(config.COMPARISON_DIR / "academic_comparison_tables.xlsx", engine="openpyxl") as writer:
        df_sorted.to_excel(writer, sheet_name="Tum_Deneyler_Sirali", index=False)
        reduction_summary.to_excel(writer, sheet_name="Boyut_Indirgeme_Ozeti", index=False)
        piv_f1.to_excel(writer, sheet_name="Pivot_F1_Macro")
        piv_acc.to_excel(writer, sheet_name="Pivot_Accuracy")
        piv_auc.to_excel(writer, sheet_name="Pivot_ROC_AUC")
        piv_time.to_excel(writer, sheet_name="Pivot_Egitim_Suresi")

    metadata = export_best_model_bundle(best_overall, calibration_info)
    t050 = calibration_info.get("test_at_050", {})
    tcal = calibration_info.get("test_at_calibrated", {})

    summary_text = (
        "PROJE 2 (E-POSTA OLTALAMA TESPİTİ — STRATEJİ B) — KARŞILAŞTIRMA ÖZETİ\n"
        + "=" * 72 + "\n"
        f"Toplam Deney Sayısı : {len(df_sorted)}\n\n"
        "1) GENEL EN İYİ MODEL (Deploy Edilecek Model):\n"
        f"   Algoritma        : {best_overall['model_name']}\n"
        f"   Veri Temsili     : {best_overall['reduction_method']} ({best_overall['n_features']} boyut)\n"
        f"   Accuracy         : {best_overall['accuracy']:.4f}\n"
        f"   F1-Macro         : {best_overall['f1_macro']:.4f} (Overfit Gap: {best_overall['overfit_gap']:+.4f})\n"
        f"   Sensitivity/Spec : {best_overall['sensitivity']:.4f} / {best_overall['specificity']:.4f}\n"
        f"   ROC-AUC          : {best_overall['roc_auc']}\n"
        f"   Eğitim Süresi    : {best_overall['train_time_sec']:.2f} sn\n\n"
        "2) KARAR EŞİĞİ KALİBRASYONU (3-Fold OOF — False Positive Kontrolü):\n"
        f"   Kalibre Eşik     : {calibration_info['decision_threshold']:.2f} (Varsayılan: 0.50)\n"
        f"   Test FP Sayısı   : {t050.get('false_positives')} -> {tcal.get('false_positives')}\n"
        f"   Specificity      : {t050.get('specificity')} -> {tcal.get('specificity')}\n"
        f"   Sensitivity      : {t050.get('sensitivity')} -> {tcal.get('sensitivity')}\n"
        f"   Kalibre F1-Macro : {tcal.get('f1_macro')}\n\n"
        "3) EN İYİ BOYUT İNDİRGENMİŞ MODEL:\n"
        f"   Algoritma        : {best_reduced['model_name']}\n"
        f"   Yöntem           : {best_reduced['reduction_method']} ({best_reduced['n_features']} boyut, %{best_reduced['reduction_pct']} azaltma)\n"
        f"   Accuracy         : {best_reduced['accuracy']:.4f}\n"
        f"   F1-Macro         : {best_reduced['f1_macro']:.4f} (Overfit Gap: {best_reduced['overfit_gap']:+.4f})\n"
        f"   ROC-AUC          : {best_reduced['roc_auc']}\n"
        f"   Eğitim Süresi    : {best_reduced['train_time_sec']:.2f} sn\n\n"
        "Deployment Paketi Konumları:\n"
        f"   - {config.BEST_MODEL_DIR}\n"
        f"   - {config.BACKEND_ARTIFACTS_DIR}\n"
    )
    with open(config.COMPARISON_DIR / "best_model_report.txt", "w", encoding="utf-8") as f:
        f.write(summary_text)

    print(summary_text, flush=True)
    return df_sorted, metadata


if __name__ == "__main__":
    run_comparison()