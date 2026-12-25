import json
import shutil
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns

import config


def _collect_all_results(all_results=None) -> pd.DataFrame:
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

    fig, ax = plt.subplots(figsize=(10.5, 6.2))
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
    ax.set_title("Performans vs. Eğitim Süresi Dengesi (F1-Macro vs. Log Süre)")
    ax.set_xlabel("Eğitim Süresi — Saniye (Logaritmik Ölçek)")
    ax.set_ylabel("F1-Macro Skoru")
    ax.grid(True, alpha=0.3)
    ax.legend(bbox_to_anchor=(1.02, 1), loc="upper left", fontsize=8.5)
    plt.tight_layout()
    plt.savefig(config.COMPARISON_DIR / "07_f1_vs_train_time.png", dpi=300)
    plt.close()


def export_best_model_bundle(best_row: pd.Series):
    """
    En iyi modeli, on isleyicileri (tfidf, scaler, label_encoder, varsa reducer)
    ve ortak Python modullerini hem outputs/best_model hem de backend/artifacts
    klasorune kopyalar.
    """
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
        (config.ML_DIR / "feature_extractor.py", "feature_extractor.py"),
        (config.ML_DIR / "autoencoder.py", "autoencoder.py"),
    ]

    has_reducer = reduction != "Original"
    if has_reducer:
        reducer_src = config.PREPROCESSED_DIR / f"reducer_{reduction.lower()}.joblib"
        files_to_copy.append((reducer_src, "reducer.joblib"))

    with open(config.PREPROCESSED_DIR / "preprocessing_summary.json", "r", encoding="utf-8") as f:
        prep_meta = json.load(f)

    metadata = {
        "model_name": best_row["model_name"],
        "model_slug": best_row["model_slug"],
        "reduction_method": reduction,
        "has_reducer": has_reducer,
        "n_features_used": int(best_row["n_features"]),
        "original_features": int(prep_meta["total_original_features"]),
        "reduction_pct": float(best_row["reduction_pct"]),
        "classes": prep_meta["classes"],
        "metrics": {
            "accuracy": float(best_row["accuracy"]),
            "precision_macro": float(best_row["precision_macro"]),
            "recall_macro": float(best_row["recall_macro"]),
            "f1_macro": float(best_row["f1_macro"]),
            "f1_weighted": float(best_row["f1_weighted"]),
            "mcc": float(best_row["mcc"]),
            "cohen_kappa": float(best_row["cohen_kappa"]),
            "roc_auc_macro": float(best_row["roc_auc_macro"]) if pd.notna(best_row["roc_auc_macro"]) else None,
            "train_time_sec": float(best_row["train_time_sec"]),
            "infer_ms_per_sample": float(best_row["infer_ms_per_sample"]),
        },
    }

    for target_dir in targets:
        for src, dst_name in files_to_copy:
            shutil.copy2(src, target_dir / dst_name)
        with open(target_dir / "model_metadata.json", "w", encoding="utf-8") as f:
            json.dump(metadata, f, indent=2, ensure_ascii=False)

    return metadata


def run_comparison(all_results=None):
    config.ensure_directories()
    df = _collect_all_results(all_results)

    print("=" * 70)
    print(f"[KARŞILAŞTIRMA] {len(df)} deney birleştiriliyor ve analiz ediliyor...")
    print("=" * 70)

    df_sorted = df.sort_values(
        by=["f1_macro", "mcc", "roc_auc_macro", "accuracy", "train_time_sec"],
        ascending=[False, False, False, False, True],
    ).reset_index(drop=True)

    df_sorted.to_csv(config.COMPARISON_DIR / "all_models_comparison.csv", index=False, encoding="utf-8-sig")

    # Heatmaps ve Pivot Tablolar
    piv_f1 = _plot_heatmap(df, "f1_macro", "F1-Macro Skor Karşılaştırması (Algoritma × Boyut İndirgeme)", "01_heatmap_f1_macro.png")
    piv_acc = _plot_heatmap(df, "accuracy", "Accuracy Karşılaştırması (Algoritma × Boyut İndirgeme)", "02_heatmap_accuracy.png")
    piv_mcc = _plot_heatmap(df, "mcc", "MCC (Matthews Correlation Coefficient) Karşılaştırması", "03_heatmap_mcc.png")
    piv_auc = _plot_heatmap(df, "roc_auc_macro", "ROC-AUC (Macro) Karşılaştırması", "04_heatmap_roc_auc.png")
    piv_time = _plot_heatmap(df, "train_time_sec", "Eğitim Süresi (sn) Karşılaştırması", "05_heatmap_train_time.png", fmt=".2f", cmap="OrRd")
    piv_kappa = df.pivot(index="model_name", columns="reduction_method", values="cohen_kappa")
    piv_kappa = piv_kappa[[m for m in config.REDUCTION_METHODS if m in piv_kappa.columns]]

    # Gruplu sütun ve Pareto grafikleri
    _plot_grouped_bar(df, "f1_macro", "F1-Macro Skoru", "Algoritmalara Göre F1-Macro Karşılaştırması", "06_grouped_bar_f1.png")
    _plot_f1_vs_train_time(df)

    # Excel çalışma kitabı
    with pd.ExcelWriter(config.COMPARISON_DIR / "academic_comparison_tables.xlsx", engine="openpyxl") as writer:
        df_sorted.to_excel(writer, sheet_name="Tum_Deneyler_Sirali", index=False)
        piv_f1.to_excel(writer, sheet_name="Pivot_F1_Macro")
        piv_acc.to_excel(writer, sheet_name="Pivot_Accuracy")
        piv_mcc.to_excel(writer, sheet_name="Pivot_MCC")
        piv_kappa.to_excel(writer, sheet_name="Pivot_Cohens_Kappa")
        piv_auc.to_excel(writer, sheet_name="Pivot_ROC_AUC")
        piv_time.to_excel(writer, sheet_name="Pivot_Egitim_Suresi")

    best_overall = df_sorted.iloc[0]
    df_reduced_only = df_sorted[df_sorted["reduction_method"] != "Original"]
    best_reduced = df_reduced_only.iloc[0]

    metadata = export_best_model_bundle(best_overall)

    summary_text = (
        "PHISHING URL TESPİTİ — KARŞILAŞTIRMA VE EN İYİ MODEL ÖZETİ\n"
        + "=" * 68 + "\n"
        f"Toplam Deney Sayısı : {len(df_sorted)} (8 Algoritma × 5 Veri Temsili)\n\n"
        "1) GENEL EN İYİ MODEL (Deploy Edilecek Model):\n"
        f"   Algoritma        : {best_overall['model_name']}\n"
        f"   Veri Temsili     : {best_overall['reduction_method']} ({best_overall['n_features']} boyut)\n"
        f"   Accuracy         : {best_overall['accuracy']:.4f}\n"
        f"   F1-Macro         : {best_overall['f1_macro']:.4f}\n"
        f"   MCC              : {best_overall['mcc']:.4f}\n"
        f"   Cohen's Kappa    : {best_overall['cohen_kappa']:.4f}\n"
        f"   ROC-AUC (Macro)  : {best_overall['roc_auc_macro']}\n"
        f"   Eğitim Süresi    : {best_overall['train_time_sec']:.2f} sn\n\n"
        "2) EN İYİ BOYUT İNDİRGENMİŞ MODEL:\n"
        f"   Algoritma        : {best_reduced['model_name']}\n"
        f"   Yöntem           : {best_reduced['reduction_method']} ({best_reduced['n_features']} boyut, %{best_reduced['reduction_pct']} azaltma)\n"
        f"   Accuracy         : {best_reduced['accuracy']:.4f}\n"
        f"   F1-Macro         : {best_reduced['f1_macro']:.4f}\n"
        f"   MCC              : {best_reduced['mcc']:.4f}\n"
        f"   Cohen's Kappa    : {best_reduced['cohen_kappa']:.4f}\n"
        f"   ROC-AUC (Macro)  : {best_reduced['roc_auc_macro']}\n"
        f"   Eğitim Süresi    : {best_reduced['train_time_sec']:.2f} sn\n\n"
        f"Deployment Paketi Konumları:\n"
        f"   - {config.BEST_MODEL_DIR}\n"
        f"   - {config.BACKEND_ARTIFACTS_DIR}\n"
    )
    with open(config.COMPARISON_DIR / "best_model_report.txt", "w", encoding="utf-8") as f:
        f.write(summary_text)

    print(summary_text)
    return df_sorted, metadata


if __name__ == "__main__":
    run_comparison()