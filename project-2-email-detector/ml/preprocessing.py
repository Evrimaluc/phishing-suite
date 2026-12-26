import json
import time
import joblib
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns

from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder, StandardScaler
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.decomposition import PCA, FastICA
from sklearn.discriminant_analysis import LinearDiscriminantAnalysis
from sklearn.manifold import TSNE, LocallyLinearEmbedding

import config
from email_extractor import (
    CUSTOM_STOP_WORDS,
    STRUCTURAL_FEATURE_NAMES,
    clean_text_for_tfidf,
    extract_structural_matrix,
)
from autoencoder import BottleneckAutoencoder


def _load_and_standardize_dataset(path) -> tuple[pd.DataFrame, int]:
    df = pd.read_csv(path, low_memory=False)
    raw_count = len(df)
    cols_lower = {c.lower().strip(): c for c in df.columns}

    if "text_combined" in cols_lower:
        text_series = df[cols_lower["text_combined"]].fillna("").astype(str)
    elif "email text" in cols_lower:
        text_series = df[cols_lower["email text"]].fillna("").astype(str)
    elif "body" in cols_lower and "subject" in cols_lower:
        text_series = (
            df[cols_lower["subject"]].fillna("").astype(str)
            + "\n"
            + df[cols_lower["body"]].fillna("").astype(str)
        )
    elif "body" in cols_lower:
        text_series = df[cols_lower["body"]].fillna("").astype(str)
    elif "text" in cols_lower:
        text_series = df[cols_lower["text"]].fillna("").astype(str)
    else:
        raise ValueError(f"Uygun metin sütunu bulunamadı: {df.columns.tolist()}")

    label_col = next(
        (cols_lower[c] for c in ["label", "email type", "type", "class", "spam"] if c in cols_lower),
        None,
    )
    if label_col is None:
        raise ValueError(f"Uygun etiket sütunu bulunamadı: {df.columns.tolist()}")

    def normalize_label(val):
        s = str(val).strip().lower()
        if s in {"1", "1.0", "phishing", "phishing email", "spam", "malicious", "true"}:
            return "phishing"
        if s in {"0", "0.0", "safe", "safe email", "ham", "legitimate", "benign", "false"}:
            return "safe"
        return None

    out_dict = {
        "text": text_series.str.strip(),
        "label": df[label_col].map(normalize_label),
    }
    if "strat_key" in cols_lower:
        out_dict["strat_key"] = df[cols_lower["strat_key"]].fillna("").astype(str)

    out = pd.DataFrame(out_dict)
    out = out.dropna(subset=["label"])
    out = out[out["text"].str.len() >= 15]
    out = out.drop_duplicates(subset=["text"]).reset_index(drop=True)
    return out, raw_count


def _plot_class_distribution(df_clean: pd.DataFrame, df_sampled: pd.DataFrame):
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5))
    order = ["safe", "phishing"]
    palette = {"safe": "#0D9488", "phishing": "#DC2626"}

    sns.countplot(data=df_clean, x="label", order=order, hue="label", palette=palette, legend=False, ax=axes[0])
    axes[0].set_title(f"Temiz Veri Seti Sınıf Dağılımı (n={len(df_clean):,})")
    axes[0].set_xlabel("Sınıf")
    axes[0].set_ylabel("E-posta Sayısı")

    sns.countplot(data=df_sampled, x="label", order=order, hue="label", palette=palette, legend=False, ax=axes[1])
    axes[1].set_title(f"Dengeli Eğitim+Test Havuzu (n={len(df_sampled):,})")
    axes[1].set_xlabel("Sınıf")
    axes[1].set_ylabel("E-posta Sayısı")

    plt.tight_layout()
    plt.savefig(config.EDA_PLOTS_DIR / "01_class_distribution.png", dpi=300)
    plt.close()


def _plot_pca_variance(pca: PCA):
    cum_var = np.cumsum(pca.explained_variance_ratio_) * 100
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.plot(range(1, len(cum_var) + 1), cum_var, marker="o", markersize=3, linewidth=2, color="#D97706")
    ax.axhline(y=cum_var[-1], color="#DC2626", linestyle="--", label=f"Toplam Açıklanan Varyans: %{cum_var[-1]:.2f}")
    ax.set_title(f"PCA Kümülatif Açıklanan Varyans ({len(cum_var)} Bileşen)")
    ax.set_xlabel("Bileşen Sayısı")
    ax.set_ylabel("Kümülatif Varyans (%)")
    ax.grid(True, alpha=0.3)
    ax.legend()
    plt.tight_layout()
    plt.savefig(config.EDA_PLOTS_DIR / "02_pca_explained_variance.png", dpi=300)
    plt.close()


def _plot_autoencoder_loss(ae: BottleneckAutoencoder):
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.plot(range(1, len(ae.loss_curve_) + 1), ae.loss_curve_, marker="o", markersize=4, linewidth=2, color="#0D9488")
    ax.set_title("Autoencoder Eğitim Kayıp Eğrisi (MSE Loss)")
    ax.set_xlabel("Epoch")
    ax.set_ylabel("Kayıp (Loss)")
    ax.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig(config.EDA_PLOTS_DIR / "03_autoencoder_loss_curve.png", dpi=300)
    plt.close()


def _plot_2d_embedding(X_2d, y_labels, class_names, title: str, filename: str):
    fig, ax = plt.subplots(figsize=(8, 6))
    color_map = {"safe": "#0D9488", "phishing": "#DC2626"}
    for idx, cls_name in enumerate(class_names):
        mask = y_labels == idx
        ax.scatter(
            X_2d[mask, 0], X_2d[mask, 1],
            s=14, alpha=0.65, label=cls_name, color=color_map.get(cls_name, "#6366F1"),
        )
    ax.set_title(title)
    ax.set_xlabel("Bileşen 1")
    ax.set_ylabel("Bileşen 2")
    ax.legend(title="Sınıf")
    ax.grid(True, alpha=0.25)
    plt.tight_layout()
    plt.savefig(config.EDA_PLOTS_DIR / filename, dpi=300)
    plt.close()


def _plot_lda_1d(X_lda, y_labels, class_names):
    fig, ax = plt.subplots(figsize=(8, 4.8))
    color_map = {"safe": "#0D9488", "phishing": "#DC2626"}
    for idx, cls_name in enumerate(class_names):
        vals = X_lda[y_labels == idx, 0]
        sns.kdeplot(vals, fill=True, alpha=0.45, label=cls_name, color=color_map.get(cls_name, "#6366F1"), ax=ax)
    ax.set_title("LDA 1B Ayrıştırıcı Eksen Yoğunluk Dağılımı (İkili Sınıf: C - 1 = 1)")
    ax.set_xlabel("LD1 Skoru")
    ax.set_ylabel("Yoğunluk")
    ax.legend(title="Sınıf")
    ax.grid(True, alpha=0.25)
    plt.tight_layout()
    plt.savefig(config.EDA_PLOTS_DIR / "06_lda_1d_separation.png", dpi=300)
    plt.close()


def run_preprocessing():
    config.ensure_directories()
    print("=" * 70, flush=True)
    print("[PROJE 2 ÖN İŞLEME — HİBRİT 2026 + 82K] Veri seti yükleniyor...", flush=True)
    print("=" * 70, flush=True)

    if not config.DATA_PATH.exists():
        raise FileNotFoundError(
            f"Veri seti bulunamadı: {config.DATA_PATH}\n"
            "Önce 'python -u merge_datasets.py' komutunu çalıştırın."
        )

    df, raw_count = _load_and_standardize_dataset(config.DATA_PATH)
    clean_count = len(df)
    print(f"Ham satır: {raw_count:,} | Temiz & tekil e-posta: {clean_count:,}", flush=True)
    print(df["label"].value_counts(), flush=True)

    # Sınıf dengesini (%50/%50) kesin koru; SAMPLES_PER_CLASS None ise maksimum kapasiteyi kullan
    min_class_count = int(df["label"].value_counts().min())
    per_class = (
        min_class_count
        if config.SAMPLES_PER_CLASS is None
        else min(min_class_count, int(config.SAMPLES_PER_CLASS))
    )

    sampled_parts = []
    for _, group in df.groupby("label"):
        sampled_parts.append(group.sample(n=per_class, random_state=config.RANDOM_STATE))
    df_sampled = pd.concat(sampled_parts, ignore_index=True)
    df_sampled = df_sampled.sample(frac=1.0, random_state=config.RANDOM_STATE).reset_index(drop=True)
    print(f"Dengeli havuz toplamı: {len(df_sampled):,} ({per_class:,} Safe + {per_class:,} Phishing)", flush=True)

    _plot_class_distribution(df, df_sampled)

    # Tutarlı etiket eşlemesi: 0 = safe, 1 = phishing
    label_encoder = LabelEncoder()
    label_encoder.classes_ = np.array(["safe", "phishing"])
    y = np.where(df_sampled["label"].values == "phishing", 1, 0).astype(np.int64)
    class_names = label_encoder.classes_.tolist()

    # Kaynak x Sınıf tabakalı bölme (sıfır veri sızıntısı ve sıfır kaynak yanlılığı)
    strat_target = (
        df_sampled["strat_key"].values
        if "strat_key" in df_sampled.columns and df_sampled["strat_key"].nunique() >= 2
        else y
    )

    texts_train, texts_test, y_train, y_test = train_test_split(
        df_sampled["text"].values,
        y,
        test_size=config.TEST_SIZE,
        stratify=strat_target,
        random_state=config.RANDOM_STATE,
    )
    print(f"Train boyutu: {len(texts_train):,} | Test boyutu: {len(texts_test):,}", flush=True)

    # 1) 9 Uzunluktan Bağımsız Yapısal Öznitelik
    print(f"[ÖN İŞLEME] {len(STRUCTURAL_FEATURE_NAMES)} uzunluktan bağımsız yapısal öznitelik çıkarılıyor...", flush=True)
    t0 = time.perf_counter()
    X_struct_train = extract_structural_matrix(texts_train)
    X_struct_test = extract_structural_matrix(texts_test)
    print(f"  -> Tamamlandı ({time.perf_counter() - t0:.2f} sn)", flush=True)

    # 2) Temizlenmiş TF-IDF (2500 boyut, sublinear_tf=True — yalnızca train'de fit!)
    print(f"[ÖN İŞLEME] TF-IDF (word 1-2 gram, max_features={config.TFIDF_MAX_FEATURES}) hesaplanıyor...", flush=True)
    t0 = time.perf_counter()
    clean_train = [clean_text_for_tfidf(t) for t in texts_train]
    clean_test = [clean_text_for_tfidf(t) for t in texts_test]

    tfidf = TfidfVectorizer(
        ngram_range=(1, 2),
        max_features=config.TFIDF_MAX_FEATURES,
        min_df=getattr(config, "TFIDF_MIN_DF", 5),
        max_df=getattr(config, "TFIDF_MAX_DF", 0.85),
        token_pattern=r"(?u)\b[a-z]{3,}\b",
        stop_words=CUSTOM_STOP_WORDS,
        sublinear_tf=True,
        dtype=np.float32,
    )
    X_tfidf_train = tfidf.fit_transform(clean_train).toarray().astype(np.float32)
    X_tfidf_test = tfidf.transform(clean_test).toarray().astype(np.float32)
    print(f"  -> TF-IDF tamamlandı ({time.perf_counter() - t0:.2f} sn)", flush=True)

    # Birleştirme: 9 + 2500 = 2509 boyut
    X_train_raw = np.hstack([X_struct_train, X_tfidf_train]).astype(np.float32)
    X_test_raw = np.hstack([X_struct_test, X_tfidf_test]).astype(np.float32)
    total_features = X_train_raw.shape[1]
    print(f"Toplam Orijinal Öznitelik Boyutu: {total_features}", flush=True)

    scaler = StandardScaler()
    X_train_orig = scaler.fit_transform(X_train_raw).astype(np.float32)
    X_test_orig = scaler.transform(X_test_raw).astype(np.float32)

    reduction_stats = {
        "Original": {
            "n_features": int(total_features),
            "reduction_pct": 0.0,
            "fit_time_sec": 0.0,
        }
    }
    datasets = {"Original": (X_train_orig, X_test_orig)}
    reducers = {}

    # 3) PCA (randomized SVD ile 69k x 2509 üzerinde hızlı ve kararlı)
    print(f"[BOYUT İNDİRGEME] PCA ({config.PCA_COMPONENTS} bileşen) uygulanıyor...", flush=True)
    t0 = time.perf_counter()
    pca = PCA(
        n_components=config.PCA_COMPONENTS,
        svd_solver="randomized",
        random_state=config.RANDOM_STATE,
    )
    X_train_pca = pca.fit_transform(X_train_orig).astype(np.float32)
    X_test_pca = pca.transform(X_test_orig).astype(np.float32)
    pca_time = time.perf_counter() - t0
    _plot_pca_variance(pca)
    datasets["PCA"] = (X_train_pca, X_test_pca)
    reducers["PCA"] = pca
    reduction_stats["PCA"] = {
        "n_features": int(X_train_pca.shape[1]),
        "reduction_pct": round((1 - X_train_pca.shape[1] / total_features) * 100, 2),
        "fit_time_sec": round(pca_time, 3),
        "explained_variance_pct": round(float(np.sum(pca.explained_variance_ratio_) * 100), 2),
    }
    print(f"  -> PCA tamamlandı ({pca_time:.2f} sn) | Varyans: %{reduction_stats['PCA']['explained_variance_pct']}", flush=True)

    # 4) FastICA
    print(f"[BOYUT İNDİRGEME] FastICA ({config.ICA_COMPONENTS} bileşen) uygulanıyor...", flush=True)
    t0 = time.perf_counter()
    ica = FastICA(
        n_components=config.ICA_COMPONENTS,
        max_iter=400,
        tol=1e-2,
        whiten="unit-variance",
        random_state=config.RANDOM_STATE,
    )
    X_train_ica = ica.fit_transform(X_train_orig).astype(np.float32)
    X_test_ica = ica.transform(X_test_orig).astype(np.float32)
    ica_time = time.perf_counter() - t0
    datasets["ICA"] = (X_train_ica, X_test_ica)
    reducers["ICA"] = ica
    reduction_stats["ICA"] = {
        "n_features": int(X_train_ica.shape[1]),
        "reduction_pct": round((1 - X_train_ica.shape[1] / total_features) * 100, 2),
        "fit_time_sec": round(ica_time, 3),
    }
    print(f"  -> FastICA tamamlandı ({ica_time:.2f} sn)", flush=True)

    # 5) LDA (İkili sınıfta C - 1 = 1 bileşen)
    print("[BOYUT İNDİRGEME] LDA (1 bileşen — ikili sınıflandırma) uygulanıyor...", flush=True)
    t0 = time.perf_counter()
    lda = LinearDiscriminantAnalysis(n_components=1, solver="svd")
    X_train_lda = lda.fit_transform(X_train_orig, y_train).astype(np.float32)
    X_test_lda = lda.transform(X_test_orig).astype(np.float32)
    lda_time = time.perf_counter() - t0
    _plot_lda_1d(X_test_lda, y_test, class_names)
    datasets["LDA"] = (X_train_lda, X_test_lda)
    reducers["LDA"] = lda
    reduction_stats["LDA"] = {
        "n_features": int(X_train_lda.shape[1]),
        "reduction_pct": round((1 - X_train_lda.shape[1] / total_features) * 100, 2),
        "fit_time_sec": round(lda_time, 3),
    }
    print(f"  -> LDA tamamlandı ({lda_time:.2f} sn)", flush=True)

    # 6) Autoencoder (2509 -> 256 -> 64 -> 256 -> 2509)
    print(f"[BOYUT İNDİRGEME] Autoencoder ({config.AUTOENCODER_LATENT_DIM} latent boyut) eğitiliyor...", flush=True)
    t0 = time.perf_counter()
    ae = BottleneckAutoencoder(
        hidden_dim=256,
        latent_dim=config.AUTOENCODER_LATENT_DIM,
        max_iter=35,
        batch_size=256,
        random_state=config.RANDOM_STATE,
    )
    ae.fit(X_train_orig)
    X_train_ae = ae.transform(X_train_orig)
    X_test_ae = ae.transform(X_test_orig)
    ae_time = time.perf_counter() - t0
    ae_mse = ae.reconstruction_mse(X_test_orig)
    _plot_autoencoder_loss(ae)
    datasets["Autoencoder"] = (X_train_ae, X_test_ae)
    reducers["Autoencoder"] = ae
    reduction_stats["Autoencoder"] = {
        "n_features": int(X_train_ae.shape[1]),
        "reduction_pct": round((1 - X_train_ae.shape[1] / total_features) * 100, 2),
        "fit_time_sec": round(ae_time, 3),
        "test_reconstruction_mse": round(ae_mse, 4),
    }
    print(f"  -> Autoencoder tamamlandı ({ae_time:.2f} sn) | Test MSE: {ae_mse:.4f}", flush=True)

    # 7) 2B Manifold Görselleştirmeleri (t-SNE ve LLE)
    print(f"[GÖRSELLEŞTİRME] t-SNE ve LLE 2B ayrışma grafikleri çiziliyor (n={config.MANIFOLD_VIZ_SAMPLES})...", flush=True)
    viz_n = min(config.MANIFOLD_VIZ_SAMPLES, len(X_test_pca))
    _, X_viz, _, y_viz = train_test_split(
        X_test_pca, y_test, test_size=viz_n, stratify=y_test, random_state=config.RANDOM_STATE
    )

    X_tsne = TSNE(
        n_components=2, perplexity=30, init="pca", learning_rate="auto", random_state=config.RANDOM_STATE
    ).fit_transform(X_viz)
    _plot_2d_embedding(
        X_tsne, y_viz, class_names,
        "t-SNE 2B E-posta Sınıf Ayrışması (Test Örneklemi)",
        "04_tsne_2d_visualization.png",
    )

    X_lle = LocallyLinearEmbedding(
        n_components=2, n_neighbors=15, random_state=config.RANDOM_STATE
    ).fit_transform(X_viz)
    _plot_2d_embedding(
        X_lle, y_viz, class_names,
        "LLE (Locally Linear Embedding) 2B Manifold Ayrışması",
        "05_lle_2d_visualization.png",
    )

    # Diske kayıt
    print("[ÖN İŞLEME] Nesneler ve veri matrisleri outputs/preprocessed/ içine kaydediliyor...", flush=True)
    joblib.dump(tfidf, config.PREPROCESSED_DIR / "tfidf.joblib", compress=3)
    joblib.dump(scaler, config.PREPROCESSED_DIR / "scaler.joblib", compress=3)
    joblib.dump(label_encoder, config.PREPROCESSED_DIR / "label_encoder.joblib", compress=3)
    for name, red_obj in reducers.items():
        joblib.dump(red_obj, config.PREPROCESSED_DIR / f"reducer_{name.lower()}.joblib", compress=3)

    np.save(config.PREPROCESSED_DIR / "y_train.npy", y_train)
    np.save(config.PREPROCESSED_DIR / "y_test.npy", y_test)
    for name, (x_tr, x_te) in datasets.items():
        np.save(config.PREPROCESSED_DIR / f"X_train_{name.lower()}.npy", x_tr)
        np.save(config.PREPROCESSED_DIR / f"X_test_{name.lower()}.npy", x_te)

    summary_meta = {
        "strategy": "Hybrid_82k_Plus_Modern2026_Balanced_50_50",
        "raw_rows": raw_count,
        "clean_unique_rows": clean_count,
        "sampled_rows": len(df_sampled),
        "train_rows": len(texts_train),
        "test_rows": len(texts_test),
        "classes": class_names,
        "structural_feature_count": len(STRUCTURAL_FEATURE_NAMES),
        "tfidf_feature_count": int(X_tfidf_train.shape[1]),
        "total_original_features": int(total_features),
        "reduction_stats": reduction_stats,
    }
    with open(config.PREPROCESSED_DIR / "preprocessing_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary_meta, f, indent=2, ensure_ascii=False)

    print("[ÖN İŞLEME] Başarıyla tamamlandı!\n", flush=True)
    return summary_meta


if __name__ == "__main__":
    run_preprocessing()