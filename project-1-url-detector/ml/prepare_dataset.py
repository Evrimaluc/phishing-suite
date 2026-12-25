import json
import zipfile
from pathlib import Path
import pandas as pd

import config
from feature_extractor import (
    canonicalize_url,
    extract_hostname,
    SHORTENER_DOMAINS,
)

BASE_DIR = Path(__file__).resolve().parent
MALICIOUS_CSV = config.DATA_PATH
CURATED_CSV = BASE_DIR / "curated_phish_dataset.csv"

# Tranco dosyasını .csv veya .zip halinde otomatik bulur
TRANCO_CANDIDATES = [
    BASE_DIR / "top-1m.csv",
    BASE_DIR / "tranco.csv",
    BASE_DIR / "top-1m.csv.zip",
]


def _load_tranco_dataframe() -> tuple[pd.DataFrame, str]:
    for path in TRANCO_CANDIDATES:
        if not path.exists():
            continue

        if path.suffix.lower() == ".zip":
            with zipfile.ZipFile(path, "r") as zf:
                csv_members = [m for m in zf.namelist() if m.lower().endswith(".csv")]
                if not csv_members:
                    raise ValueError(f"ZIP içinde CSV bulunamadı: {path}")
                with zf.open(csv_members[0]) as f:
                    df_t = pd.read_csv(f, header=None, names=["rank", "domain"])
        else:
            df_t = pd.read_csv(path, header=None, names=["rank", "domain"])

        # Başlık satırı varsa (rank,domain) temizle
        df_t["rank"] = pd.to_numeric(df_t["rank"], errors="coerce")
        df_t = df_t.dropna(subset=["rank", "domain"]).copy()
        df_t["rank"] = df_t["rank"].astype(int)
        df_t["domain"] = df_t["domain"].astype(str).str.strip().str.lower()
        return df_t, path.name

    raise FileNotFoundError(
        "Tranco veri seti bulunamadı! https://tranco-list.eu/top-1m.csv.zip adresinden indirip "
        f"'top-1m.csv' veya 'top-1m.csv.zip' olarak şu klasöre koyun: {BASE_DIR}"
    )


def build_curated_dataset():
    config.ensure_directories()
    print("=" * 72)
    print("[VERİ BİRLEŞTİRME] malicious_phish.csv + Tranco Top 1M uyumluluk kontrolü")
    print("=" * 72)

    if not MALICIOUS_CSV.exists():
        raise FileNotFoundError(f"Ana veri seti bulunamadı: {MALICIOUS_CSV}")

    # 1) Ana veri setini yükle ve kanonize et
    df_main = pd.read_csv(MALICIOUS_CSV)
    df_main.columns = [c.strip().lower() for c in df_main.columns]
    if "url" not in df_main.columns or "type" not in df_main.columns:
        raise ValueError(f"Beklenen 'url' ve 'type' sütunları yok: {df_main.columns.tolist()}")

    raw_main_rows = len(df_main)
    df_main = df_main.dropna(subset=["url", "type"]).copy()
    df_main["url"] = df_main["url"].astype(str).str.strip()
    df_main["type"] = df_main["type"].astype(str).str.strip().str.lower()
    df_main["canonical_url"] = df_main["url"].apply(canonicalize_url)
    df_main = df_main[df_main["canonical_url"].str.len() >= 4]
    df_main = df_main[df_main["canonical_url"].str.contains(".", regex=False)]

    # Çelişkili etiketli kanonik URL'leri çıkar
    label_counts = df_main.groupby("canonical_url")["type"].nunique()
    conflicting = set(label_counts[label_counts > 1].index)
    conflict_rows = int(df_main["canonical_url"].isin(conflicting).sum())
    if conflicting:
        df_main = df_main[~df_main["canonical_url"].isin(conflicting)]

    df_main = df_main.drop_duplicates(subset=["canonical_url"]).reset_index(drop=True)
    df_main["source"] = "malicious_phish"
    df_main["is_bare_domain"] = ~df_main["canonical_url"].str.contains("/", regex=False)

    # Zararlı sınıflardaki tüm hostname'leri çıkar (Tranco çapraz çakışma kilidi)
    malicious_mask = df_main["type"] != "benign"
    malicious_hosts = set(df_main.loc[malicious_mask, "canonical_url"].apply(extract_hostname))
    existing_canonical = set(df_main["canonical_url"])

    print(
        f"[1/3] malicious_phish.csv: {raw_main_rows:,} ham -> {len(df_main):,} temiz kanonik kayıt "
        f"(çelişkili çıkarılan: {conflict_rows:,})"
    )

    # 2) Tranco Top 1M'i yükle ve 4 güvenlik kilidinden geçir
    df_tranco, tranco_file = _load_tranco_dataframe()
    raw_tranco_rows = len(df_tranco)

    df_tranco["canonical_url"] = df_tranco["domain"].apply(canonicalize_url)
    df_tranco = df_tranco[df_tranco["canonical_url"].str.contains(".", regex=False)]
    df_tranco = df_tranco[~df_tranco["canonical_url"].str.contains("/", regex=False)]
    df_tranco = df_tranco.drop_duplicates(subset=["canonical_url"])

    # Kilit 1: URL kısaltıcıları benign havuzuna alma
    df_tranco = df_tranco[~df_tranco["canonical_url"].isin(SHORTENER_DOMAINS)]

    # Kilit 2: Zararlı sınıflarda geçen hiçbir domain'i Tranco'dan alma (sıfır kontaminasyon)
    overlap_malicious = int(df_tranco["canonical_url"].isin(malicious_hosts).sum())
    df_tranco = df_tranco[~df_tranco["canonical_url"].isin(malicious_hosts)]

    # Kilit 3: malicious_phish içinde zaten bulunan kayıtları tekrar ekleme
    overlap_existing = int(df_tranco["canonical_url"].isin(existing_canonical).sum())
    df_tranco = df_tranco[~df_tranco["canonical_url"].isin(existing_canonical)]

    # Kilit 4: Güvenilir seçim — Tranco içindeki tüm temiz .tr domain'leri (en fazla 8.000)
    # + Global Top 100.000'den ilk 40.000 yüksek itibarlı alan adı
    tr_domains = df_tranco[df_tranco["canonical_url"].str.endswith(".tr")].head(8000).copy()
    tr_domains["source"] = "tranco_tr"

    global_domains = (
        df_tranco[
            (~df_tranco["canonical_url"].str.endswith(".tr"))
            & (df_tranco["rank"] <= 100_000)
        ]
        .head(40_000)
        .copy()
    )
    global_domains["source"] = "tranco_global"

    df_tranco_selected = pd.concat([tr_domains, global_domains], ignore_index=True)
    df_tranco_formatted = pd.DataFrame({
        "url": df_tranco_selected["canonical_url"],
        "canonical_url": df_tranco_selected["canonical_url"],
        "type": "benign",
        "source": df_tranco_selected["source"],
        "is_bare_domain": True,
    })

    print(
        f"[2/3] {tranco_file}: {raw_tranco_rows:,} ham | "
        f"Zararlı çakışması elenen: {overlap_malicious:,} | Mevcut kopya elenen: {overlap_existing:,} | "
        f"Seçilen temiz Tranco: {len(df_tranco_formatted):,} "
        f"({len(tr_domains):,} .tr + {len(global_domains):,} global)"
    )

    # 3) Ortak şemada birleştir ve kaydet
    cols = ["url", "canonical_url", "type", "source", "is_bare_domain"]
    df_merged = pd.concat([df_main[cols], df_tranco_formatted[cols]], ignore_index=True)
    df_merged = df_merged.drop_duplicates(subset=["canonical_url"]).reset_index(drop=True)

    df_merged.to_csv(CURATED_CSV, index=False, encoding="utf-8")

    report = {
        "malicious_phish_raw_rows": raw_main_rows,
        "malicious_phish_clean_rows": len(df_main),
        "conflicting_label_rows_removed": conflict_rows,
        "tranco_file": tranco_file,
        "tranco_raw_rows": raw_tranco_rows,
        "tranco_malicious_overlap_removed": overlap_malicious,
        "tranco_existing_overlap_removed": overlap_existing,
        "tranco_tr_added": len(tr_domains),
        "tranco_global_added": len(global_domains),
        "curated_total_rows": len(df_merged),
        "class_counts": df_merged["type"].value_counts().to_dict(),
        "source_counts": df_merged["source"].value_counts().to_dict(),
    }
    report_path = config.OUTPUT_DIR / "dataset_merge_report.json"
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)

    print(f"[3/3] Birleştirilmiş veri seti kaydedildi: {CURATED_CSV}")
    print("\n--- SINIF DAĞILIMI (CURATED) ---")
    print(df_merged["type"].value_counts())
    print("\n--- KAYNAK DAĞILIMI ---")
    print(df_merged["source"].value_counts())
    print(f"\nRapor: {report_path}")
    print("=" * 72)


if __name__ == "__main__":
    build_curated_dataset()