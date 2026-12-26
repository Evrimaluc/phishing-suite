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
)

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
    fig, ax = plt.subplots(figsize=(6, 5))
    sns.heatmap(
        cm,
        annot=True,
        fmt="d",
        cmap="YlOrBr",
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


def _save_roc_curve(y_true, y_proba, title, save_path):
    fpr, tpr, _ = roc_curve(y_true, y_proba[:, 1])
    roc_auc = auc(fpr, tpr)
    fig, ax = plt.subplots(figsize=(6.5, 5))
    ax.plot(fpr, tpr, lw=2.2, color="#D97706", label=f"Phishing ROC (AUC = {roc_auc:.4f})")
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


def _save_model_own_plot(df_res: pd.DataFrame, model_display_name: str, save_path):
    fig, axes = plt.subplots(1, 2, figsize=(13, 5))
    x = np.arange(len(df_res))
    w = 0.35

    axes[0].bar(x - w / 2, df_res["accuracy"], w, label="Accuracy", color="#0D9488")
    axes[0].bar(x + w / 2, df_res["f1_macro"], w, label="F1-Macro", color="#D97706")
    axes[0].set_xticks(x)
    axes[0].set_xticklabels(df_res["reduction_method"], rotation=15)
    axes[0].set_ylim(0, 1.05)
    axes[0].set_title(f"{model_display_name} — Boyut İndirgeme Performansı")
    axes[0].set_ylabel("Skor")
    axes[0].legend()
    axes[0].grid(axis="y", alpha=0.3)

    axes[1].bar(df_res["reduction_method"], df_res["train_time_sec"], color="#B45309")
    axes[1].set_title(f"{model_display_name} — Eğitim Süresi (sn)")
    axes[1].set_ylabel("Süre (saniye)")
    axes[1].tick_params(axis="x", rotation=15)
    axes[1].grid(axis="y", alpha=0.3)

    plt.tight_layout()
    plt.savefig(save_path, dpi=300)
    plt.close()


def train_and_evaluate_across_reductions(model_slug: str, model_display_name: str, model_factory):
    datasets, y_train, y_test, label_encoder, prep_meta = load_preprocessed_data()
    class_names = label_encoder.classes_.tolist()

    model_dir = config.MODELS_OUTPUT_DIR / model_slug
    model_dir.mkdir(parents=True, exist_ok=True)

    print("-" * 70, flush=True)
    print(f"[MODEL EĞİTİMİ] {model_display_name} ({model_slug})", flush=True)
    print("-" * 70, flush=True)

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

        # Test tahmin ve çıkarım süresi
        t0 = time.perf_counter()
        y_pred = clf.predict(X_te)
        infer_ms = ((time.perf_counter() - t0) / len(X_te)) * 1000.0

        # Aşırı öğrenme (overfitting) kontrolü
        y_train_pred = clf.predict(X_tr)
        train_f1 = float(f1_score(y_train, y_train_pred, average="macro", zero_division=0))

        # Olasılık ve ROC-AUC
        y_proba = clf.predict_proba(X_te) if hasattr(clf, "predict_proba") else None
        roc_auc = float(roc_auc_score(y_test, y_proba[:, 1])) if y_proba is not None else float("nan")

        # İkili sınıflandırma metrikleri
        tn, fp, fn, tp = confusion_matrix(y_test, y_pred).ravel()
        sensitivity = float(tp / max(tp + fn, 1))
        specificity = float(tn / max(tn + fp, 1))

        acc = float(accuracy_score(y_test, y_pred))
        prec_macro = float(precision_score(y_test, y_pred, average="macro", zero_division=0))
        rec_macro = float(recall_score(y_test, y_pred, average="macro", zero_division=0))
        f1_macro = float(f1_score(y_test, y_pred, average="macro", zero_division=0))
        f1_weighted = float(f1_score(y_test, y_pred, average="weighted", zero_division=0))

        # Modeli kaydet
        model_file = method_dir / "model.joblib"
        joblib.dump(clf, model_file, compress=3)

        # Grafikler
        _save_confusion_matrix(
            y_test, y_pred, class_names,
            f"{model_display_name} ({method}) — Confusion Matrix",
            method_dir / "confusion_matrix.png",
        )
        if y_proba is not None:
            _save_roc_curve(
                y_test, y_proba,
                f"{model_display_name} ({method}) — ROC Eğrisi",
                method_dir / "roc_curve.png",
            )

        # Sınıflandırma raporu
        cls_rep = classification_report(y_test, y_pred, target_names=class_names, digits=4)
        with open(method_dir / "classification_report.txt", "w", encoding="utf-8") as f:
            f.write(f"Model: {model_display_name} | Veri Temsili: {method}\n")
            f.write("=" * 60 + "\n")
            f.write(cls_rep)
            f.write(f"\nSensitivity (Recall-Phishing): {sensitivity:.4f}\n")
            f.write(f"Specificity (Recall-Safe)    : {specificity:.4f}\n")
            f.write(f"ROC-AUC                      : {roc_auc:.4f}\n")
            f.write(f"Train F1-Macro               : {train_f1:.4f} (Gap: {train_f1 - f1_macro:+.4f})\n")

        row = {
            "model_slug": model_slug,
            "model_name": model_display_name,
            "reduction_method": method,
            "n_features": int(X_tr.shape[1]),
            "reduction_pct": prep_meta["reduction_stats"][method]["reduction_pct"],
            "accuracy": round(acc, 4),
            "precision_macro": round(prec_macro, 4),
            "recall_macro": round(rec_macro, 4),
            "sensitivity": round(sensitivity, 4),
            "specificity": round(specificity, 4),
            "f1_macro": round(f1_macro, 4),
            "f1_weighted": round(f1_weighted, 4),
            "train_f1_macro": round(train_f1, 4),
            "overfit_gap": round(train_f1 - f1_macro, 4),
            "roc_auc": round(roc_auc, 4) if not np.isnan(roc_auc) else None,
            "train_time_sec": round(train_time, 4),
            "infer_ms_per_sample": round(infer_ms, 4),
            "model_path": str(model_file),
        }
        with open(method_dir / "metrics.json", "w", encoding="utf-8") as f:
            json.dump(row, f, indent=2, ensure_ascii=False)

        results.append(row)
        print(
            f"  [{method:11s}] Boyut: {X_tr.shape[1]:3d} | Acc: {acc:.4f} | "
            f"F1: {f1_macro:.4f} (Gap: {train_f1 - f1_macro:+.4f}) | "
            f"AUC: {roc_auc:.4f} | Süre: {train_time:.2f} sn",
            flush=True,
        )

    df_res = pd.DataFrame(results)
    df_res.to_csv(model_dir / "metrics_summary.csv", index=False, encoding="utf-8-sig")
    _save_model_own_plot(df_res, model_display_name, model_dir / "summary_comparison.png")
    print(f"  -> {model_display_name} çıktıları kaydedildi: {model_dir}\n", flush=True)
    return results