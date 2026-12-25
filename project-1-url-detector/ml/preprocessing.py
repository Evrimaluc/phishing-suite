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
from feature_extractor import extract_lexical_matrix, LEXICAL_FEATURE_NAMES
from autoencoder import BottleneckAutoencoder


def _plot_class_distribution(df_raw: pd.DataFrame, df_sampled: pd.DataFrame):
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))
    sns.countplot(data=df_raw, x="type", order=sorted(df_raw["type"].unique()), ax=axes[0], palette="viridis", hue="type", legend=False)
    axes[0].set_title(f"Ham Veri Seti Sınıf Dağılımı (n={len(df_raw):,})")
    axes[0].set_xlabel("Sınıf")
    axes[0].set_ylabel("Örnek Sayısı")

    sns.countplot(data=df_sampled, x="type", order=sorted(df_sampled["type"].unique()), ax=axes[1], palette="magma", hue="type", legend=False)
    axes[1].set_title(f"Dengeli Örneklem Sınıf Dağılımı (n={len(df_sampled):,})")
    axes[1].set_xlabel("Sınıf")
    axes[1].set_ylabel("Örnek Sayısı")

    plt.tight_layout()
    plt.savefig(config.EDA_PLOTS_DIR / "01_class_distribution.png", dpi=300)
    plt.close()


def _plot_pca_variance(pca: PCA):
    cum_var = np.cumsum(pca.explained_variance_ratio_) * 100
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.plot(range(1, len(cum_var) + 1), cum_var, marker="o", markersize=3, linewidth=2, color="#6D28D9")
    ax.axhline(y=cum_var[-1], color="#EC4899", linestyle="--", label=f"Toplam Açıklanan Varyans: %{cum_var[-1]:.2f}")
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
    palette = sns.color_palette("tab10", len(class_names))
    for idx, cls_name in enumerate(class_names):
        mask = y_labels == idx
        ax.scatter(X_2d[mask, 0], X_2d[mask, 1], s=14, alpha=0.65, label=cls_name, color=palette[idx])
    ax.set_title(title)
    ax.set_xlabel("Bileşen 1")
    ax.set_ylabel("Bileşen 2")
    ax.legend(title="Sınıf")
    ax.grid(True, alpha=0.25)
    plt.tight_layout()
    plt.savefig(config.EDA_PLOTS_DIR / filename, dpi=300)
    plt.close()


def run_preprocessing():
    config.ensure_directories()
    print("=" * 70)
    print("[ÖN İŞLEME] Veri seti yükleniyor ve temizleniyor...")
    print("=" * 70)

    if not config.DATA_PATH.exists():
        raise FileNotFoundError(f"Veri seti bulunamadı: {config.DATA_PATH}")

    df = pd.read_csv(config.DATA_PATH)
    df.columns = [c.strip().lower() for c in df.columns]

    # Sütun adlarını normalize et
    if "url" not in df.columns or "type" not in df.columns:
        raise ValueError(f"Beklenen 'url' ve 'type' sütunları yok. Bulunan: {df.columns.tolist()}")

    raw_count = len(df)
    df = df.dropna(subset=["url", "type"]).copy()
    df["url"] = df["url"].astype(str).str.strip()
    df["type"] = df["type"].astype(str).str.strip().str.lower()
    df = df[df["url"].str.len() > 0]
    df = df.drop_duplicates(subset=["url"]).reset_index(drop=True)
    clean_count = len(df)
    print(f"Ham satır: {raw_count:,} | Temiz & tekil satır: {clean_count:,}")

    # Dengeli Stratified Örnekleme
    sampled_parts = []
    for cls_name, group in df.groupby("type"):
        n_take = min(len(group), config.SAMPLES_PER_CLASS)
        sampled_parts.append(group.sample(n=n_take, random_state=config.RANDOM_STATE))
    df_sampled = pd.concat(sampled_parts, ignore_index=True)
    df_sampled = df_sampled.sample(frac=1.0, random_state=config.RANDOM_STATE).reset_index(drop=True)
    print(f"Örneklenen toplam kayıt: {len(df_sampled):,}")
    print(df_sampled["type"].value_counts())

    _plot_class_distribution(df, df_sampled)

    # Etiket kodlama
    label_encoder = LabelEncoder()
    y = label_encoder.fit_transform(df_sampled["type"].values)
    class_names = label_encoder.classes_.tolist()
    n_classes = len(class_names)

    # ÖNCE Train / Test ayrımı (Data Leakage önleme)
    urls_train, urls_test, y_train, y_test = train_test_split(
        df_sampled["url"].values,
        y,
        test_size=config.TEST_SIZE,
        stratify=y,
        random_state=config.RANDOM_STATE,
    )
    print(f"Train boyutu: {len(urls_train):,} | Test boyutu: {len(urls_test):,}")

    # 1) Lexical Öznitelikler (25 adet)
    print("[ÖN İŞLEME] 25 Lexical URL özniteliği çıkarılıyor...")
    t0 = time.perf_counter()
    X_lex_train = extract_lexical_matrix(urls_train)
    X_lex_test = extract_lexical_matrix(urls_test)
    print(f"Lexical çıkarım tamamlandı ({time.perf_counter() - t0:.2f} sn)")

    # 2) Karakter N-gram TF-IDF (500 boyut - sadece train'de fit!)
    print(f"[ÖN İŞLEME] TF-IDF (char_wb 3-5, max_features={config.TFIDF_MAX_FEATURES}) hesaplanıyor...")
    t0 = time.perf_counter()
    tfidf = TfidfVectorizer(
        analyzer="char_wb",
        ngram_range=(3, 5),
        max_features=config.TFIDF_MAX_FEATURES,
        sublinear_tf=True,
        dtype=np.float32,
    )
    X_tfidf_train = tfidf.fit_transform(urls_train).toarray().astype(np.float32)
    X_tfidf_test = tfidf.transform(urls_test).toarray().astype(np.float32)
    print(f"TF-IDF tamamlandı ({time.perf_counter() - t0:.2f} sn)")

    # Birleştirme: 25 + 500 = 525 boyut
    X_train_raw = np.hstack([X_lex_train, X_tfidf_train]).astype(np.float32)
    X_test_raw = np.hstack([X_lex_test, X_tfidf_test]).astype(np.float32)
    total_features = X_train_raw.shape[1]
    print(f"Toplam Orijinal Öznitelik Boyutu: {total_features}")

    # Ölçekleme (sadece train'de fit!)
    scaler = StandardScaler()
    X_train_orig = scaler.fit_transform(X_train_raw).astype(np.float32)
    X_test_orig = scaler.transform(X_test_raw).astype(np.float32)

    # Boyut İndirgeme Süre & İstatistik Kaydı
    reduction_stats = {
        "Original": {
            "n_features": int(total_features),
            "reduction_pct": 0.0,
            "fit_time_sec": 0.0,
        }
    }
    datasets = {"Original": (X_train_orig, X_test_orig)}
    reducers = {}

    # 3) PCA
    print(f"[BOYUT İNDİRGEME] PCA ({config.PCA_COMPONENTS} bileşen) uygulanıyor...")
    t0 = time.perf_counter()
    pca = PCA(n_components=config.PCA_COMPONENTS, random_state=config.RANDOM_STATE)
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
    print(f"  -> PCA tamamlandı ({pca_time:.2f} sn) | Açıklanan varyans: %{reduction_stats['PCA']['explained_variance_pct']}")

    # 4) ICA (FastICA)
    print(f"[BOYUT İNDİRGEME] FastICA ({config.ICA_COMPONENTS} bileşen) uygulanıyor...")
    t0 = time.perf_counter()
    ica = FastICA(
        n_components=config.ICA_COMPONENTS,
        max_iter=500,
        tol=1e-3,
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
    print(f"  -> FastICA tamamlandı ({ica_time:.2f} sn)")

    # 5) LDA (maksimum C - 1 bileşen = 3)
    lda_components = min(n_classes - 1, total_features)
    print(f"[BOYUT İNDİRGEME] LDA ({lda_components} bileşen) uygulanıyor...")
    t0 = time.perf_counter()
    lda = LinearDiscriminantAnalysis(n_components=lda_components, solver="svd")
    X_train_lda = lda.fit_transform(X_train_orig, y_train).astype(np.float32)
    X_test_lda = lda.transform(X_test_orig).astype(np.float32)
    lda_time = time.perf_counter() - t0
    datasets["LDA"] = (X_train_lda, X_test_lda)
    reducers["LDA"] = lda
    reduction_stats["LDA"] = {
        "n_features": int(X_train_lda.shape[1]),
        "reduction_pct": round((1 - X_train_lda.shape[1] / total_features) * 100, 2),
        "fit_time_sec": round(lda_time, 3),
    }
    print(f"  -> LDA tamamlandı ({lda_time:.2f} sn)")

    # 6) Autoencoder (525 -> 256 -> 64 -> 256 -> 525)
    print(f"[BOYUT İNDİRGEME] Autoencoder ({config.AUTOENCODER_LATENT_DIM} latent boyut) eğitiliyor...")
    t0 = time.perf_counter()
    ae = BottleneckAutoencoder(
        hidden_dim=256,
        latent_dim=config.AUTOENCODER_LATENT_DIM,
        max_iter=100,
        batch_size=256,
        random_state=config.RANDOM_STATE,
    )
    ae.fit(X_train_orig)
    X_train_ae = ae.transform(X_train_orig)
    X_test_ae = ae.transform(X_test_orig)
    ae_time = time.perf_counter() - t0
    ae_test_mse = ae.reconstruction_mse(X_test_orig)
    _plot_autoencoder_loss(ae)
    datasets["Autoencoder"] = (X_train_ae, X_test_ae)
    reducers["Autoencoder"] = ae
    reduction_stats["Autoencoder"] = {
        "n_features": int(X_train_ae.shape[1]),
        "reduction_pct": round((1 - X_train_ae.shape[1] / total_features) * 100, 2),
        "fit_time_sec": round(ae_time, 3),
        "test_reconstruction_mse": round(ae_test_mse, 4),
    }
    print(f"  -> Autoencoder tamamlandı ({ae_time:.2f} sn) | Test MSE: {ae_test_mse:.4f}")

    # 7) Görselleştirme için t-SNE ve LLE (Test setinden stratified alt örneklem)
    print(f"[GÖRSELLEŞTİRME] t-SNE ve LLE 2B ayrışma grafikleri çiziliyor (n={config.MANIFOLD_VIZ_SAMPLES})...")
    viz_n = min(config.MANIFOLD_VIZ_SAMPLES, len(X_test_pca))
    _, X_viz, _, y_viz = train_test_split(
        X_test_pca, y_test, test_size=viz_n, stratify=y_test, random_state=config.RANDOM_STATE
    )

    tsne = TSNE(n_components=2, perplexity=30, random_state=config.RANDOM_STATE, init="pca", learning_rate="auto")
    X_tsne_2d = tsne.fit_transform(X_viz)
    _plot_2d_embedding(
        X_tsne_2d, y_viz, class_names,
        "t-SNE 2B Sınıf Ayrışması (Test Örneklemi)",
        "04_tsne_2d_visualization.png",
    )

    lle = LocallyLinearEmbedding(n_components=2, n_neighbors=15, random_state=config.RANDOM_STATE)
    X_lle_2d = lle.fit_transform(X_viz)
    _plot_2d_embedding(
        X_lle_2d, y_viz, class_names,
        "LLE (Locally Linear Embedding) 2B Manifold Ayrışması",
        "05_lle_2d_visualization.png",
    )

    # LDA ilk 2 bileşenini de 2B görselleştirme olarak kaydet
    if X_test_lda.shape[1] >= 2:
        _plot_2d_embedding(
            X_test_lda, y_test, class_names,
            "LDA (Linear Discriminant Analysis) 2B Sınıf Ayrışması",
            "06_lda_2d_visualization.png",
        )

    # Tüm ön işleme nesnelerini ve veri matrislerini diske kaydet
    print("[ÖN İŞLEME] Nesneler ve veri matrisleri kaydediliyor...")
    joblib.dump(tfidf, config.PREPROCESSED_DIR / "tfidf.joblib")
    joblib.dump(scaler, config.PREPROCESSED_DIR / "scaler.joblib")
    joblib.dump(label_encoder, config.PREPROCESSED_DIR / "label_encoder.joblib")
    for name, red_obj in reducers.items():
        joblib.dump(red_obj, config.PREPROCESSED_DIR / f"reducer_{name.lower()}.joblib")

    np.save(config.PREPROCESSED_DIR / "y_train.npy", y_train)
    np.save(config.PREPROCESSED_DIR / "y_test.npy", y_test)
    for name, (x_tr, x_te) in datasets.items():
        np.save(config.PREPROCESSED_DIR / f"X_train_{name.lower()}.npy", x_tr)
        np.save(config.PREPROCESSED_DIR / f"X_test_{name.lower()}.npy", x_te)

    summary_meta = {
        "raw_rows": raw_count,
        "clean_unique_rows": clean_count,
        "sampled_rows": len(df_sampled),
        "train_rows": len(urls_train),
        "test_rows": len(urls_test),
        "classes": class_names,
        "lexical_feature_count": len(LEXICAL_FEATURE_NAMES),
        "tfidf_feature_count": int(X_tfidf_train.shape[1]),
        "total_original_features": int(total_features),
        "reduction_stats": reduction_stats,
    }
    with open(config.PREPROCESSED_DIR / "preprocessing_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary_meta, f, indent=2, ensure_ascii=False)

    print("[ÖN İŞLEME] Tamamlandı! Tüm dosyalar outputs/preprocessed/ içine kaydedildi.\n")
    return summary_meta


if __name__ == "__main__":
    run_preprocessing()