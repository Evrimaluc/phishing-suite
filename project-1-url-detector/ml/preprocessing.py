import json
import time
from pathlib import Path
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
from feature_extractor import (
    extract_lexical_matrix,
    has_subdomain_fast,
    LEXICAL_FEATURE_NAMES,
)
from autoencoder import BottleneckAutoencoder


def _plot_class_distribution(df_raw: pd.DataFrame, df_sampled: pd.DataFrame):
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))
    sns.countplot(data=df_raw, x="type", order=sorted(df_raw["type"].unique()), ax=axes[0], palette="viridis", hue="type", legend=False)
    axes[0].set_title(f"Birleştirilmiş Temiz Havuz Dağılımı (n={len(df_raw):,})")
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


def _sample_benign_stratified(
    group: pd.DataFrame,
    n_take: int,
    target_bare_ratio: float,
    target_path_sub_ratio: float,
    seed: int,
) -> pd.DataFrame:
    """
    Benign örneklemesini 3 katmanda phishing'in doğal yapısıyla dengeler:
    1) Yolsuz kök alan adı (~%25): Tranco .tr + Tranco Global + Orijinal bare
    2) Yollu + Alt alan adlı (subdomain >= 1): phishing'in doğal subdomain oranına eşitlenir
    3) Yollu + Alt alan adsız (subdomain == 0): kalan kısım
    """
    n_bare_target = int(round(n_take * target_bare_ratio))
    n_path_sub_target = int(round(n_take * target_path_sub_ratio))

    tranco_tr_grp = group[(group["is_bare_domain"]) & (group["source"] == "tranco_tr")]
    tranco_gl_grp = group[(group["is_bare_domain"]) & (group["source"] == "tranco_global")]
    orig_bare_grp = group[(group["is_bare_domain"]) & (group["source"] == "malicious_phish")]

    path_sub_grp = group[(~group["is_bare_domain"]) & (group["has_subdomain"])]
    path_nosub_grp = group[(~group["is_bare_domain"]) & (~group["has_subdomain"])]

    parts = []
    # Katman 1: Yolsuz kök alan adları (%25 Tranco .tr, %55 Tranco Global, %20 Orijinal)
    n_tr = min(len(tranco_tr_grp), int(round(n_bare_target * 0.25)))
    n_gl = min(len(tranco_gl_grp), int(round(n_bare_target * 0.55)))
    n_ob = min(len(orig_bare_grp), n_bare_target - n_tr - n_gl)

    if n_tr > 0:
        parts.append(tranco_tr_grp.sample(n=n_tr, random_state=seed))
    if n_gl > 0:
        parts.append(tranco_gl_grp.sample(n=n_gl, random_state=seed))
    if n_ob > 0:
        parts.append(orig_bare_grp.sample(n=n_ob, random_state=seed))
    bare_taken = sum(len(p) for p in parts)

    # Katman 2: Yollu + Subdomain içeren gerçek benign URL'ler (Subdomain yanlılığını kırar)
    n_sub = min(len(path_sub_grp), n_path_sub_target, n_take - bare_taken)
    if n_sub > 0:
        parts.append(path_sub_grp.sample(n=n_sub, random_state=seed))

    # Katman 3: Yollu + Subdomain içermeyen gerçek benign URL'ler
    n_nosub = min(len(path_nosub_grp), n_take - bare_taken - n_sub)
    if n_nosub > 0:
        parts.append(path_nosub_grp.sample(n=n_nosub, random_state=seed))

    sampled = pd.concat(parts, ignore_index=True)
    print(
        f"  -> benign 3-katmanlı dengeleme (n={len(sampled):,}): "
        f"{bare_taken:,} kök [Tranco.tr={n_tr}, TrancoGlobal={n_gl}, Orijinal={n_ob}] | "
        f"{n_sub:,} yollu+subdomain (%{n_sub/len(sampled)*100:.1f}) | "
        f"{n_nosub:,} yollu+subdomainsiz (%{n_nosub/len(sampled)*100:.1f})"
    )
    return sampled


def _print_structural_bias_table(df_in: pd.DataFrame, title: str) -> dict:
    stats = {}
    print(f"\n--- {title} ---")
    print(f"{'Sınıf':12s} | {'Adet':>8s} | {'Kök Domain (%)':>14s} | {'Subdomain Var (%)':>17s}")
    print("-" * 60)
    for cls_name, grp in df_in.groupby("type"):
        bare_pct = round(float(grp["is_bare_domain"].mean() * 100.0), 2)
        sub_pct = round(float(grp["has_subdomain"].mean() * 100.0), 2)
        stats[cls_name] = {
            "count": int(len(grp)),
            "bare_domain_pct": bare_pct,
            "has_subdomain_pct": sub_pct,
        }
        print(f"{cls_name:12s} | {len(grp):8,d} | {bare_pct:13.2f}% | {sub_pct:16.2f}%")
    print()
    return stats


def run_preprocessing():
    config.ensure_directories()
    print("=" * 72)
    print("[ÖN İŞLEME] Birleştirilmiş veri seti (curated + Tranco) ve subdomain dengeleme")
    print("=" * 72)

    curated_path = Path(config.DATA_PATH).resolve().parent / "curated_phish_dataset.csv"
    if not curated_path.exists():
        raise FileNotFoundError(
            f"Birleştirilmiş veri seti bulunamadı: {curated_path}\n"
            "Önce 'python prepare_dataset.py' komutunu çalıştırın."
        )

    df = pd.read_csv(curated_path)
    df["url"] = df["url"].astype(str).str.strip()
    df["canonical_url"] = df["canonical_url"].astype(str).str.strip()
    df["type"] = df["type"].astype(str).str.strip().str.lower()
    df["source"] = df["source"].astype(str).str.strip()
    df["is_bare_domain"] = df["is_bare_domain"].astype(bool)
    df["has_subdomain"] = df["canonical_url"].apply(has_subdomain_fast)

    clean_count = len(df)
    print(f"Curated veri havuzu: {clean_count:,} benzersiz kanonik kayıt")
    before_bias_stats = _print_structural_bias_table(df, "ÖRNEKLEME ÖNCESİ YAPISAL DAĞILIM (HAVUZ)")

    # Phishing sınıfının doğal bare-domain ve yollu+subdomain oranlarını ölç
    phishing_df = df[df["type"] == "phishing"]
    phishing_bare_ratio = float(phishing_df["is_bare_domain"].mean()) if len(phishing_df) > 0 else 0.25
    phishing_sub_total_ratio = float(phishing_df["has_subdomain"].mean()) if len(phishing_df) > 0 else 0.28

    target_benign_bare_ratio = round(min(max(phishing_bare_ratio, 0.22), 0.26), 4)
    # Benign toplam subdomain oranını phishing'e eşitle (bare kısmında Tranco=0 olduğundan yollu kısımdan karşılanır)
    target_benign_path_sub_ratio = round(min(max(phishing_sub_total_ratio, 0.22), 0.42), 4)

    sampled_parts = []
    for cls_name, group in df.groupby("type"):
        n_take = min(len(group), config.SAMPLES_PER_CLASS)
        if cls_name == "benign":
            sampled_parts.append(
                _sample_benign_stratified(
                    group,
                    n_take,
                    target_benign_bare_ratio,
                    target_benign_path_sub_ratio,
                    config.RANDOM_STATE,
                )
            )
        else:
            sampled_parts.append(group.sample(n=n_take, random_state=config.RANDOM_STATE))

    df_sampled = pd.concat(sampled_parts, ignore_index=True)
    df_sampled = df_sampled.sample(frac=1.0, random_state=config.RANDOM_STATE).reset_index(drop=True)
    after_bias_stats = _print_structural_bias_table(df_sampled, "ÖRNEKLEME SONRASI YAPISAL DAĞILIM (DENGELİ)")

    _plot_class_distribution(df, df_sampled)

    label_encoder = LabelEncoder()
    y = label_encoder.fit_transform(df_sampled["type"].values)
    class_names = label_encoder.classes_.tolist()
    n_classes = len(class_names)

    # ÖNCE Train / Test ayrımı (Data Leakage önleme)
    (
        raw_train, raw_test,
        canon_train, canon_test,
        bare_train, bare_test,
        sub_train, sub_test,
        y_train, y_test,
    ) = train_test_split(
        df_sampled["url"].values,
        df_sampled["canonical_url"].values,
        df_sampled["is_bare_domain"].values,
        df_sampled["has_subdomain"].values,
        y,
        test_size=config.TEST_SIZE,
        stratify=y,
        random_state=config.RANDOM_STATE,
    )
    print(f"Train boyutu: {len(raw_train):,} | Test boyutu: {len(raw_test):,}")

    # 1) Lexical Öznitelikler (32 adet)
    print(f"[ÖN İŞLEME] {len(LEXICAL_FEATURE_NAMES)} Lexical URL özniteliği çıkarılıyor...")
    t0 = time.perf_counter()
    X_lex_train = extract_lexical_matrix(raw_train)
    X_lex_test = extract_lexical_matrix(raw_test)
    print(f"Lexical çıkarım tamamlandı ({time.perf_counter() - t0:.2f} sn)")

    # 2) Karakter N-gram TF-IDF (500 boyut — gürültülü nadir n-gramlar min_df=5 ile elenir)
    print(f"[ÖN İŞLEME] Kanonik TF-IDF (char_wb 3-5, max_features={config.TFIDF_MAX_FEATURES}, min_df=5) hesaplanıyor...")
    t0 = time.perf_counter()
    tfidf = TfidfVectorizer(
        analyzer="char_wb",
        ngram_range=(3, 5),
        max_features=config.TFIDF_MAX_FEATURES,
        min_df=5,
        max_df=0.90,
        sublinear_tf=True,
        dtype=np.float32,
    )
    X_tfidf_train = tfidf.fit_transform(canon_train).toarray().astype(np.float32)
    X_tfidf_test = tfidf.transform(canon_test).toarray().astype(np.float32)
    print(f"TF-IDF tamamlandı ({time.perf_counter() - t0:.2f} sn)")

    # Birleştirme: 32 + 500 = 532 boyut
    X_train_raw = np.hstack([X_lex_train, X_tfidf_train]).astype(np.float32)
    X_test_raw = np.hstack([X_lex_test, X_tfidf_test]).astype(np.float32)
    total_features = X_train_raw.shape[1]
    print(f"Toplam Orijinal Öznitelik Boyutu: {total_features}")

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

    # 5) LDA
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

    # 6) Autoencoder
    print(f"[BOYUT İNDİRGEME] Autoencoder ({config.AUTOENCODER_LATENT_DIM} latent boyut) eğitiliyor...")
    t0 = time.perf_counter()
    ae = BottleneckAutoencoder(
        hidden_dim=256,
        latent_dim=config.AUTOENCODER_LATENT_DIM,
        max_iter=250,
        batch_size=512,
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

    # 7) Görselleştirme için t-SNE, LLE ve LDA 2B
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

    if X_test_lda.shape[1] >= 2:
        _plot_2d_embedding(
            X_test_lda, y_test, class_names,
            "LDA (Linear Discriminant Analysis) 2B Sınıf Ayrışması",
            "06_lda_2d_visualization.png",
        )

    # Diske kaydet
    print("[ÖN İŞLEME] Nesneler ve veri matrisleri kaydediliyor...")
    joblib.dump(tfidf, config.PREPROCESSED_DIR / "tfidf.joblib")
    joblib.dump(scaler, config.PREPROCESSED_DIR / "scaler.joblib")
    joblib.dump(label_encoder, config.PREPROCESSED_DIR / "label_encoder.joblib")
    for name, red_obj in reducers.items():
        joblib.dump(red_obj, config.PREPROCESSED_DIR / f"reducer_{name.lower()}.joblib")

    np.save(config.PREPROCESSED_DIR / "y_train.npy", y_train)
    np.save(config.PREPROCESSED_DIR / "y_test.npy", y_test)
    np.save(config.PREPROCESSED_DIR / "bare_test.npy", bare_test)
    np.save(config.PREPROCESSED_DIR / "sub_test.npy", sub_test)
    for name, (x_tr, x_te) in datasets.items():
        np.save(config.PREPROCESSED_DIR / f"X_train_{name.lower()}.npy", x_tr)
        np.save(config.PREPROCESSED_DIR / f"X_test_{name.lower()}.npy", x_te)

    summary_meta = {
        "dataset_sources": ["malicious_phish.csv", "Tranco Top 1M"],
        "curated_pool_rows": clean_count,
        "structural_bias_before_sampling": before_bias_stats,
        "structural_bias_after_sampling": after_bias_stats,
        "sampled_rows": len(df_sampled),
        "train_rows": len(raw_train),
        "test_rows": len(raw_test),
        "classes": class_names,
        "protocol_and_www_normalized": True,
        "subdomain_balanced": True,
        "lexical_feature_names": LEXICAL_FEATURE_NAMES,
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