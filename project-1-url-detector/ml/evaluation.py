import json
import time
import joblib
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns

from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    roc_auc_score,
    roc_curve,
    auc,
    confusion_matrix,
    classification_report,
    matthews_corrcoef,
    cohen_kappa_score,
)
from sklearn.preprocessing import label_binarize

import config


def load_preprocessed_data():
    y_train = np.load(config.PREPROCESSED_DIR / "y_train.npy")
    y_test = np.load(config.PREPROCESSED_DIR / "y_test.npy")
    label_encoder = joblib.load(config.PREPROCESSED_DIR / "label_encoder.joblib")
    with open(config.PREPROCESSED_DIR / "preprocessing_summary.json", "r", encoding="utf-8") as f:
        prep_meta = json.load(f)

    datasets = {}
    for method in config.REDUCTION_METHODS:
        X_tr = np.load(config.PREPROCESSED_DIR / f"X_train_{method.lower()}.npy")
        X_te = np.load(config.PREPROCESSED_DIR / f"X_test_{method.lower()}.npy")
        datasets[method] = (X_tr, X_te)

    return datasets, y_train, y_test, label_encoder, prep_meta


def _save_confusion_matrix(y_true, y_pred, class_names, title, save_path):
    cm = confusion_matrix(y_true, y_pred)
    fig, ax = plt.subplots(figsize=(6.5, 5.5))
    sns.heatmap(
        cm,
        annot=True,
        fmt="d",
        cmap="Purples",
        xticklabels=class_names,
        yticklabels=class_names,
        ax=ax,
    )
    ax.set_title(title)
    ax.set_xlabel("Tahmin Edilen Sınıf")
    ax.set_ylabel("Gerçek Sınıf")
    plt.tight_layout()
    plt.savefig(save_path, dpi=300)
    plt.close()


def _save_roc_curve(y_true, y_proba, class_names, title, save_path):
    n_classes = len(class_names)
    fig, ax = plt.subplots(figsize=(7, 5.5))

    if n_classes == 2:
        fpr, tpr, _ = roc_curve(y_true, y_proba[:, 1])
        roc_auc = auc(fpr, tpr)
        ax.plot(fpr, tpr, lw=2, label=f"ROC (AUC = {roc_auc:.4f})")
    else:
        y_bin = label_binarize(y_true, classes=list(range(n_classes)))
        for i, cls_name in enumerate(class_names):
            fpr, tpr, _ = roc_curve(y_bin[:, i], y_proba[:, i])
            roc_auc = auc(fpr, tpr)
            ax.plot(fpr, tpr, lw=1.8, label=f"{cls_name} (AUC = {roc_auc:.4f})")

    ax.plot([0, 1], [0, 1], "k--", lw=1, alpha=0.6)
    ax.set_xlim([0.0, 1.0])
    ax.set_ylim([0.0, 1.02])
    ax.set_xlabel("Yanlış Pozitif Oranı (FPR)")
    ax.set_ylabel("Doğru Pozitif Oranı (TPR)")
    ax.set_title(title)
    ax.legend(loc="lower right")
    ax.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig(save_path, dpi=300)
    plt.close()


def _save_model_own_comparison_plot(df_results: pd.DataFrame, model_display_name: str, save_path):
    fig, axes = plt.subplots(1, 2, figsize=(13, 5))

    x = np.arange(len(df_results))
    width = 0.26
    axes[0].bar(x - width, df_results["accuracy"], width, label="Accuracy", color="#6366F1")
    axes[0].bar(x, df_results["f1_macro"], width, label="F1-Macro", color="#EC4899")
    axes[0].bar(x + width, df_results["mcc"], width, label="MCC", color="#0EA5E9")
    axes[0].set_xticks(x)
    axes[0].set_xticklabels(df_results["reduction_method"], rotation=15)
    axes[0].set_ylim(0, 1.05)
    axes[0].set_title(f"{model_display_name} — Boyut İndirgeme Performansı")
    axes[0].set_ylabel("Skor")
    axes[0].legend()
    axes[0].grid(axis="y", alpha=0.3)

    axes[1].bar(df_results["reduction_method"], df_results["train_time_sec"], color="#14B8A6")
    axes[1].set_title(f"{model_display_name} — Eğitim Süresi (sn)")
    axes[1].set_ylabel("Süre (saniye)")
    axes[1].tick_params(axis="x", rotation=15)
    axes[1].grid(axis="y", alpha=0.3)

    plt.tight_layout()
    plt.savefig(save_path, dpi=300)
    plt.close()


def train_and_evaluate_across_reductions(model_slug: str, model_display_name: str, model_factory):
    """
    Verilen algoritmayi 5 veri temsili (Original, PCA, ICA, LDA, Autoencoder)
    uzerinde ayri ayri egitir, her sonucu kendi klasorune kaydeder.
    """
    datasets, y_train, y_test, label_encoder, prep_meta = load_preprocessed_data()
    class_names = label_encoder.classes_.tolist()
    n_classes = len(class_names)

    model_dir = config.MODELS_OUTPUT_DIR / model_slug
    model_dir.mkdir(parents=True, exist_ok=True)

    print("-" * 70)
    print(f"[MODEL EĞİTİMİ] {model_display_name} ({model_slug})")
    print("-" * 70)

    results = []
    for method in config.REDUCTION_METHODS:
        X_tr, X_te = datasets[method]
        method_dir = model_dir / method.lower()
        method_dir.mkdir(parents=True, exist_ok=True)

        clf = model_factory()

        # Eğitim süresi
        t0 = time.perf_counter()
        clf.fit(X_tr, y_train)
        train_time = time.perf_counter() - t0

        # Tahmin ve çıkarım süresi
        t0 = time.perf_counter()
        y_pred = clf.predict(X_te)
        infer_total_sec = time.perf_counter() - t0
        infer_ms_per_sample = (infer_total_sec / len(X_te)) * 1000.0

        # Olasılık skoru ve ROC-AUC
        if hasattr(clf, "predict_proba"):
            y_proba = clf.predict_proba(X_te)
            if n_classes == 2:
                roc_auc = float(roc_auc_score(y_test, y_proba[:, 1]))
            else:
                roc_auc = float(roc_auc_score(y_test, y_proba, multi_class="ovr", average="macro"))
        else:
            y_proba = None
            roc_auc = float("nan")

        acc = float(accuracy_score(y_test, y_pred))
        prec_macro = float(precision_score(y_test, y_pred, average="macro", zero_division=0))
        rec_macro = float(recall_score(y_test, y_pred, average="macro", zero_division=0))
        f1_macro = float(f1_score(y_test, y_pred, average="macro", zero_division=0))
        f1_weighted = float(f1_score(y_test, y_pred, average="weighted", zero_division=0))
        mcc = float(matthews_corrcoef(y_test, y_pred))
        kappa = float(cohen_kappa_score(y_test, y_pred))

        # Modeli kaydet
        model_file = method_dir / "model.joblib"
        joblib.dump(clf, model_file)

        # Grafikleri kaydet
        _save_confusion_matrix(
            y_test,
            y_pred,
            class_names,
            f"{model_display_name} ({method}) — Confusion Matrix",
            method_dir / "confusion_matrix.png",
        )
        if y_proba is not None:
            _save_roc_curve(
                y_test,
                y_proba,
                class_names,
                f"{model_display_name} ({method}) — ROC Eğrisi",
                method_dir / "roc_curve.png",
            )

        # Sınıflandırma raporu kaydet
        cls_rep = classification_report(y_test, y_pred, target_names=class_names, digits=4)
        with open(method_dir / "classification_report.txt", "w", encoding="utf-8") as f:
            f.write(f"Model: {model_display_name} | Veri Temsili: {method}\n")
            f.write(f"MCC: {mcc:.4f} | Cohen's Kappa: {kappa:.4f} | ROC-AUC: {roc_auc:.4f}\n")
            f.write("=" * 65 + "\n")
            f.write(cls_rep)

        row = {
            "model_slug": model_slug,
            "model_name": model_display_name,
            "reduction_method": method,
            "n_features": int(X_tr.shape[1]),
            "reduction_pct": prep_meta["reduction_stats"][method]["reduction_pct"],
            "accuracy": round(acc, 4),
            "precision_macro": round(prec_macro, 4),
            "recall_macro": round(rec_macro, 4),
            "f1_macro": round(f1_macro, 4),
            "f1_weighted": round(f1_weighted, 4),
            "mcc": round(mcc, 4),
            "cohen_kappa": round(kappa, 4),
            "roc_auc_macro": round(roc_auc, 4) if not np.isnan(roc_auc) else None,
            "train_time_sec": round(train_time, 4),
            "infer_ms_per_sample": round(infer_ms_per_sample, 4),
            "model_path": str(model_file),
        }
        with open(method_dir / "metrics.json", "w", encoding="utf-8") as f:
            json.dump(row, f, indent=2, ensure_ascii=False)

        results.append(row)
        print(
            f"  [{method:11s}] Boyut: {X_tr.shape[1]:3d} | "
            f"Acc: {acc:.4f} | F1: {f1_macro:.4f} | MCC: {mcc:.4f} | "
            f"Kappa: {kappa:.4f} | AUC: {roc_auc:.4f} | Eğitim: {train_time:.2f} sn"
        )

    df_res = pd.DataFrame(results)
    df_res.to_csv(model_dir / "metrics_summary.csv", index=False, encoding="utf-8-sig")
    _save_model_own_comparison_plot(df_res, model_display_name, model_dir / "summary_comparison.png")
    print(f"  -> {model_display_name} tüm çıktıları kaydedildi: {model_dir}\n")
    return results