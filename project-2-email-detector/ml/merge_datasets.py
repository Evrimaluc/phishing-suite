import re
from pathlib import Path
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent
MAIN_CSV = BASE_DIR / "phishing_email.csv"
MODERN_CSV = BASE_DIR / "phishing_legit_dataset_KD_10000.csv"
OUT_CSV = BASE_DIR / "combined_emails_balanced.csv"
RANDOM_STATE = 42


def normalize_key(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip().lower()


def normalize_label(val) -> str:
    s = str(val).strip().lower()
    return "phishing" if s in ("1", "1.0", "phishing", "spam") else "safe"


def stratified_sample_phishing(df_phish: pd.DataFrame, target_n: int, group_col: str | None) -> pd.DataFrame:
    """2026 veri setindeki 10 phishing_type kategorisini bozmadan hedef sayıya orantılı indirger."""
    if not group_col or group_col not in df_phish.columns:
        return df_phish.sample(n=target_n, random_state=RANDOM_STATE)

    counts = df_phish[group_col].value_counts()
    alloc = (counts / counts.sum() * target_n).round().astype(int)
    diff = target_n - int(alloc.sum())
    if diff != 0:
        top_key = alloc.idxmax()
        alloc[top_key] += diff

    parts = []
    for grp, grp_df in df_phish.groupby(group_col):
        k = min(len(grp_df), int(alloc.get(grp, 0)))
        if k > 0:
            parts.append(grp_df.sample(n=k, random_state=RANDOM_STATE))
    sampled = pd.concat(parts, ignore_index=True)

    # Yuvarlama kaynaklı eksiklik varsa kalanlardan tamamla
    if len(sampled) < target_n:
        used_idx = set(sampled["norm_key"])
        rem = df_phish[~df_phish["norm_key"].isin(used_idx)]
        need = target_n - len(sampled)
        sampled = pd.concat([sampled, rem.sample(n=need, random_state=RANDOM_STATE)], ignore_index=True)
    return sampled.iloc[:target_n]


def main():
    if not MAIN_CSV.exists():
        raise FileNotFoundError(f"Ana veri seti bulunamadı: {MAIN_CSV}")
    if not MODERN_CSV.exists():
        raise FileNotFoundError(f"2026 veri seti bulunamadı: {MODERN_CSV}")

    # 1) Klasik 82K veri setini yükle
    df_main = pd.read_csv(MAIN_CSV)
    text_col = "text_combined" if "text_combined" in df_main.columns else "text"
    df_main = pd.DataFrame({
        "text": df_main[text_col].fillna("").astype(str).str.strip(),
        "label": df_main["label"].map(normalize_label),
        "source": "kaggle_82k",
        "subtype": "general",
    })

    # 2) Güncel 2026 10K veri setini yükle
    df_mod = pd.read_csv(MODERN_CSV)
    df_mod = pd.DataFrame({
        "text": df_mod["text"].fillna("").astype(str).str.strip(),
        "label": df_mod["label"].map(normalize_label),
        "source": "modern_2026",
        "subtype": df_mod["phishing_type"].fillna("general").astype(str) if "phishing_type" in df_mod.columns else "general",
    })

    print(f"Ham kayıtlar -> kaggle_82k: {len(df_main):,} | modern_2026: {len(df_mod):,}")

    # 3) Birleştir, kısa/boş gürültüyü at, normalize anahtarla tekrarları ve çelişkili etiketleri sil
    df_all = pd.concat([df_main, df_mod], ignore_index=True)
    df_all = df_all[df_all["text"].str.len() >= 15].copy()
    df_all["norm_key"] = df_all["text"].map(normalize_key)

    # Aynı metnin hem safe hem phishing olarak etiketlendiği çelişkili kayıtları tamamen kaldır
    label_nunique = df_all.groupby("norm_key")["label"].transform("nunique")
    n_conflicts = int((label_nunique > 1).sum())
    df_all = df_all[label_nunique == 1].copy()

    before_dedup = len(df_all)
    df_all = df_all.drop_duplicates(subset=["norm_key"], keep="first").reset_index(drop=True)
    n_dups = before_dedup - len(df_all)
    print(f"Temizlik -> Silinen çelişkili satır: {n_conflicts:,} | Silinen tekrar eden kayıt: {n_dups:,}")

    # 4) Her iki kaynağı kendi içinde tam %50 / %50 dengele (sıfır kaynak yanlılığı)
    balanced_parts = []
    for src_name in ["kaggle_82k", "modern_2026"]:
        sub = df_all[df_all["source"] == src_name]
        safe_df = sub[sub["label"] == "safe"]
        phish_df = sub[sub["label"] == "phishing"]
        per_class = min(len(safe_df), len(phish_df))

        safe_bal = safe_df.sample(n=per_class, random_state=RANDOM_STATE)
        phish_bal = stratified_sample_phishing(
            phish_df, per_class, group_col="subtype" if src_name == "modern_2026" else None
        )
        print(
            f"  [{src_name:<11}] Tekil (safe={len(safe_df):,}, phish={len(phish_df):,}) "
            f"-> Dengeli: {per_class:,} + {per_class:,} = {per_class * 2:,}"
        )
        balanced_parts.extend([safe_bal, phish_bal])

    df_final = (
        pd.concat(balanced_parts, ignore_index=True)
        .sample(frac=1.0, random_state=RANDOM_STATE)
        .reset_index(drop=True)
    )
    df_final["strat_key"] = df_final["source"] + "_" + df_final["label"]

    # Son bütünlük kontrolü
    assert df_final["norm_key"].nunique() == len(df_final), "Tekrar eden kayıt kaldı!"
    counts = df_final["label"].value_counts()
    assert counts["safe"] == counts["phishing"], "Sınıf dengesi bozuk!"

    df_out = df_final[["text", "label", "source", "strat_key"]]
    df_out.to_csv(OUT_CSV, index=False, encoding="utf-8")

    print("\n" + "=" * 72)
    print(f"[OK] Kaydedildi: {OUT_CSV}")
    print(f"Toplam Dengeli Tekil E-posta: {len(df_out):,} (Safe: {counts['safe']:,} | Phishing: {counts['phishing']:,})")
    print("Kaynak × Sınıf Dağılımı:")
    print(df_out["strat_key"].value_counts().to_string())
    print("=" * 72)


if __name__ == "__main__":
    main()