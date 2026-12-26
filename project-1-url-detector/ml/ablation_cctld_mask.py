import time
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import accuracy_score, f1_score, matthews_corrcoef, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder, StandardScaler
from xgboost import XGBClassifier

import config
from feature_extractor import (
    IPV4_PATTERN,
    LEXICAL_FEATURE_NAMES,
    WWW_PATTERN,
    _safe_parse,
    canonicalize_url,
    extract_single_url_features,
    has_subdomain_fast,
    sanitize_raw_url,
)

SECOND_LEVEL_RESTRICTED = {"gov", "gob", "edu", "ac", "mil", "bel", "k12", "pol", "tsk"}
SECOND_LEVEL_COMMON = {"com", "co", "gen", "biz", "web", "org", "or", "av", "net", "ne"} | SECOND_LEVEL_RESTRICTED
RESTRICTED_GTLDS = {"gov", "edu", "mil"}

IDX_HOST_DOT = LEXICAL_FEATURE_NAMES.index("host_dot_count")
IDX_SUBDOMAIN = LEXICAL_FEATURE_NAMES.index("subdomain_count")
IDX_TLD_LEN = LEXICAL_FEATURE_NAMES.index("tld_length")
IDX_RESTRICTED = LEXICAL_FEATURE_NAMES.index("is_restricted_tld")

CLASS_WEIGHTS = {"benign": 0.00, "defacement": 0.70, "phishing": 0.90, "malware": 1.00}

SOFT6_PARAMS = {
    "n_estimators": 350,
    "max_depth": 9,
    "min_child_weight": 2,
    "learning_rate": 0.06,
    "subsample": 0.80,
    "colsample_bytree": 0.65,
    "reg_alpha": 0.3,
    "reg_lambda": 2.5,
    "gamma": 0.04,
    "objective": "multi:softprob",
    "eval_metric": "mlogloss",
    "tree_method": "hist",
    "random_state": config.RANDOM_STATE,
    "n_jobs": -1,
}

STRESS_URLS = [
    ("benign", "https://www.turkiye.gov.tr"),
    ("benign", "https://giris.turkiye.gov.tr/Giris/gir"),
    ("benign", "https://www.metu.edu.tr/tr/duyurular"),
    ("benign", "https://www.amazon.com.tr/gp/css/homepage.html"),
    ("benign", "https://www.tcmb.gov.tr/wps/wcm/connect/TR/TCMB+TR/Main+Menu/Temel+Faaliyetler"),
    ("benign", "https://www.bbc.co.uk/news/world"),
    ("benign", "https://www.spiegel.de/politik/deutschland"),
    ("benign", "https://www.trendyol.com/hesabim/siparislerim"),
    ("benign", "https://www.sahibinden.com/ilan/vasita-otomobil-volkswagen-2023-golf-1198472610/detay"),
    ("benign", "https://accounts.google.com/v3/signin/identifier?flowName=GlifWebSignIn&flowEntry=ServiceLogin"),
    ("benign", "https://docs.python.org/3/library/urllib.parse.html"),
    ("benign", "https://stackoverflow.com/questions/4821902/how-to-fix-index-php-update-exe-download-error"),
    ("benign", "https://scholar.google.com/scholar?hl=tr&q=phishing+url+detection+xgboost"),
    ("benign", "https://api.github.com/repos/scikit-learn/scikit-learn/releases"),
    ("benign", "https://3m.com"),
    ("phishing", "http://paypal-secure-login.verify-account-update.com/webscr?cmd=login"),
    ("phishing", "https://e-devlet-iade-sorgulama.xyz"),
    ("phishing", "https://garanti-bbva-mobil-onay.pages.dev/giris"),
    ("phishing", "https://ptt-kargo-adres-guncelleme.com/teslimat/onay"),
    ("phishing", "https://support.apple.com.account-unlock-id.net/verify"),
    ("phishing", "https://xn--gogle-1ta.com/accounts/ServiceLogin?auth=1"),
    ("malware", "http://192.168.1.45/wp-content/admin/update.exe"),
    ("malware", "http://45.133.1.92:8080/files/invoice_2026.apk"),
    ("malware", "http://cdn-update-node99.ru/bin/dropper_v2.sh"),
    ("defacement", "http://www.local-sports-club.org/index.php?option=com_users&view=profile&id=12"),
]


def _split_host_iana(hostname: str):
    parts = [p for p in hostname.split(".") if p]
    if len(parts) < 2:
        return parts, 0, False, False, 0

    last = parts[-1]
    is_cctld = len(last) == 2 and last.isalpha()
    if is_cctld and len(parts) >= 3 and parts[-2] in SECOND_LEVEL_COMMON:
        sub_cnt = max(len(parts) - 3, 0)
        is_restricted = parts[-2] in SECOND_LEVEL_RESTRICTED
        return parts, sub_cnt, True, is_restricted, 2
    sub_cnt = max(len(parts) - 2, 0)
    is_restricted = last in RESTRICTED_GTLDS
    return parts, sub_cnt, is_cctld, is_restricted, 1


def _transform_host_b1(hostname: str) -> str:
    """ccTLD -> nötr .cc (.edu/.gov korunur, .com/.xyz/.top kesinlikle kirletilmez)."""
    if not hostname or IPV4_PATTERN.search(hostname):
        return hostname
    parts, _, is_cctld, is_restricted, tld_n = _split_host_iana(hostname)
    if not is_cctld or len(parts) < 2:
        return hostname
    if tld_n == 2 and is_restricted:
        mapped = "edu" if parts[-2] in {"edu", "ac", "k12"} else "gov"
        return ".".join(parts[:-2] + [mapped])
    return ".".join(parts[:-tld_n] + ["cc"])


def _transform_host_b2(hostname: str) -> str:
    """Tam TLD-bağımsız TF-IDF: tüm alan adlarından TLD çıkarılır."""
    if not hostname or IPV4_PATTERN.search(hostname):
        return hostname
    parts, _, _, _, tld_n = _split_host_iana(hostname)
    if len(parts) <= tld_n:
        return hostname
    return ".".join(parts[:-tld_n])


def _rewrite_url_for_tfidf(raw_url: str, mode: str) -> str:
    canonical_lower = canonicalize_url(raw_url)
    if mode == "A":
        return canonical_lower

    parsed = _safe_parse(canonical_lower)
    hostname = WWW_PATTERN.sub("", (parsed.hostname or "").lower())
    if not hostname or hostname == "invalid-url":
        return canonical_lower

    new_host = _transform_host_b1(hostname) if mode == "B1" else _transform_host_b2(hostname)
    if new_host == hostname:
        return canonical_lower

    cut_indices = [i for i in (canonical_lower.find("/"), canonical_lower.find("?"), canonical_lower.find("#")) if i != -1]
    split_at = min(cut_indices) if cut_indices else len(canonical_lower)
    authority, rest = canonical_lower[:split_at], canonical_lower[split_at:]

    if "@" in authority:
        userinfo, hostport = authority.rsplit("@", 1)
        return f"{userinfo}@{hostport.replace(hostname, new_host, 1)}{rest}"
    return f"{authority.replace(hostname, new_host, 1)}{rest}"


def _extract_lex_with_cctld_neutral(raw_url: str, neutral_cctld: bool) -> list[float]:
    feats, _, summary = extract_single_url_features(raw_url)
    if not neutral_cctld:
        return feats
    hostname = summary["hostname"]
    if not hostname or IPV4_PATTERN.search(hostname):
        return feats
    parts, sub_cnt, is_cctld, is_restricted, tld_n = _split_host_iana(hostname)
    if len(parts) >= 2:
        feats = list(feats)
        feats[IDX_SUBDOMAIN] = float(sub_cnt)
        feats[IDX_HOST_DOT] = float(max(hostname.count(".") - (tld_n - 1), 0))
        feats[IDX_RESTRICTED] = 1.0 if is_restricted else 0.0
        if is_cctld:
            feats[IDX_TLD_LEN] = 3.0
    return feats


def _load_same_split():
    curated_path = Path(config.DATA_PATH).resolve().parent / "curated_phish_dataset.csv"
    df = pd.read_csv(curated_path)
    df["url"] = df["url"].astype(str).str.strip()
    df["canonical_url"] = df["canonical_url"].astype(str).str.strip()
    df["type"] = df["type"].astype(str).str.strip().str.lower()
    df["source"] = df["source"].astype(str).str.strip()
    df["is_bare_domain"] = df["is_bare_domain"].astype(bool)
    df["has_subdomain"] = df["canonical_url"].apply(has_subdomain_fast)

    phishing_df = df[df["type"] == "phishing"]
    target_bare = round(min(max(float(phishing_df["is_bare_domain"].mean()), 0.22), 0.26), 4)
    target_sub = round(min(max(float(phishing_df["has_subdomain"].mean()), 0.22), 0.42), 4)

    sampled_parts = []
    for cls_name, group in df.groupby("type"):
        n_take = min(len(group), config.SAMPLES_PER_CLASS)
        if cls_name == "benign":
            n_bare = int(round(n_take * target_bare))
            n_sub_t = int(round(n_take * target_sub))
            tr_g = group[(group["is_bare_domain"]) & (group["source"] == "tranco_tr")]
            gl_g = group[(group["is_bare_domain"]) & (group["source"] == "tranco_global")]
            ob_g = group[(group["is_bare_domain"]) & (group["source"] == "malicious_phish")]
            ps_g = group[(~group["is_bare_domain"]) & (group["has_subdomain"])]
            pn_g = group[(~group["is_bare_domain"]) & (~group["has_subdomain"])]

            n_tr = min(len(tr_g), int(round(n_bare * 0.25)))
            n_gl = min(len(gl_g), int(round(n_bare * 0.55)))
            n_ob = min(len(ob_g), n_bare - n_tr - n_gl)
            parts = [
                tr_g.sample(n=n_tr, random_state=config.RANDOM_STATE),
                gl_g.sample(n=n_gl, random_state=config.RANDOM_STATE),
                ob_g.sample(n=n_ob, random_state=config.RANDOM_STATE),
            ]
            bare_taken = n_tr + n_gl + n_ob
            n_sub = min(len(ps_g), n_sub_t, n_take - bare_taken)
            parts.append(ps_g.sample(n=n_sub, random_state=config.RANDOM_STATE))
            n_nosub = min(len(pn_g), n_take - bare_taken - n_sub)
            parts.append(pn_g.sample(n=n_nosub, random_state=config.RANDOM_STATE))
            sampled_parts.append(pd.concat(parts, ignore_index=True))
        else:
            sampled_parts.append(group.sample(n=n_take, random_state=config.RANDOM_STATE))

    df_s = pd.concat(sampled_parts, ignore_index=True).sample(frac=1.0, random_state=config.RANDOM_STATE).reset_index(drop=True)
    le = LabelEncoder()
    y = le.fit_transform(df_s["type"].values)

    raw_tr, raw_te, y_tr, y_te = train_test_split(
        df_s["url"].values, y, test_size=config.TEST_SIZE, stratify=y, random_state=config.RANDOM_STATE
    )
    return raw_tr, raw_te, y_tr, y_te, le


def _run_variant(mode: str, label: str, raw_tr, raw_te, y_tr, y_te, le):
    t0 = time.perf_counter()
    neutral_lex = mode != "A"
    X_lex_tr = np.asarray([_extract_lex_with_cctld_neutral(u, neutral_lex) for u in raw_tr], dtype=np.float32)
    X_lex_te = np.asarray([_extract_lex_with_cctld_neutral(u, neutral_lex) for u in raw_te], dtype=np.float32)

    tfidf_tr_txt = [_rewrite_url_for_tfidf(u, mode) for u in raw_tr]
    tfidf_te_txt = [_rewrite_url_for_tfidf(u, mode) for u in raw_te]

    tfidf = TfidfVectorizer(
        analyzer="char_wb", ngram_range=(3, 5), max_features=config.TFIDF_MAX_FEATURES,
        min_df=5, max_df=0.90, sublinear_tf=True, dtype=np.float32,
    )
    X_tf_tr = tfidf.fit_transform(tfidf_tr_txt).toarray().astype(np.float32)
    X_tf_te = tfidf.transform(tfidf_te_txt).toarray().astype(np.float32)

    scaler = StandardScaler()
    X_tr = scaler.fit_transform(np.hstack([X_lex_tr, X_tf_tr])).astype(np.float32)
    X_te = scaler.transform(np.hstack([X_lex_te, X_tf_te])).astype(np.float32)

    model = XGBClassifier(**SOFT6_PARAMS)
    model.fit(X_tr, y_tr)

    tr_pred = model.predict(X_tr)
    te_pred = model.predict(X_te)
    te_probs = model.predict_proba(X_te)

    tr_f1 = f1_score(y_tr, tr_pred, average="macro")
    te_f1 = f1_score(y_te, te_pred, average="macro")
    per_cls = f1_score(y_te, te_pred, average=None)
    classes = le.classes_.tolist()

    # 25 stres URL testi
    url_results = []
    ok_cnt = 0
    for expected, raw_u in STRESS_URLS:
        clean_u = sanitize_raw_url(raw_u)
        lex = np.asarray([_extract_lex_with_cctld_neutral(clean_u, neutral_lex)], dtype=np.float32)
        tf = tfidf.transform([_rewrite_url_for_tfidf(clean_u, mode)]).toarray().astype(np.float32)
        x_sc = scaler.transform(np.hstack([lex, tf])).astype(np.float32)
        probs = model.predict_proba(x_sc)[0]
        pred = classes[int(np.argmax(probs))]
        risk = sum(CLASS_WEIGHTS[c] * float(p) for c, p in zip(classes, probs)) * 100
        is_ok = pred == expected
        ok_cnt += int(is_ok)
        url_results.append((is_ok, pred, max(probs) * 100, risk))

    elapsed = time.perf_counter() - t0
    return {
        "mode": mode,
        "label": label,
        "acc": accuracy_score(y_te, te_pred),
        "f1": te_f1,
        "gap": (tr_f1 - te_f1) * 100,
        "mcc": matthews_corrcoef(y_te, te_pred),
        "auc": roc_auc_score(y_te, te_probs, multi_class="ovr", average="macro"),
        "per_cls": dict(zip(classes, per_cls)),
        "stress_ok": ok_cnt,
        "url_results": url_results,
        "sec": elapsed,
    }


def main():
    print("=" * 84)
    print("ccTLD GİZLEME ABLASYON TESTİ (Mevcut dosyalar DEĞİŞTİRİLMEZ)")
    print("=" * 84)
    raw_tr, raw_te, y_tr, y_te, le = _load_same_split()
    print(f"Aynı veri seti yüklendi -> Train: {len(raw_tr):,} | Test: {len(raw_te):,}\n")

    variants = [
        ("A", "Mevcut Baseline (Ham TLD)"),
        ("B1", "ccTLD -> .cc Maske (.com temiz)"),
        ("B2", "Tam TLD-Bagimsiz TF-IDF (TLD yok)"),
    ]
    results = []
    for mode, label in variants:
        print(f"[{mode}] {label} eğitiliyor...")
        res = _run_variant(mode, label, raw_tr, raw_te, y_tr, y_te, le)
        results.append(res)
        print(
            f"  -> Test F1: {res['f1']:.4f} | Acc: {res['acc']:.4f} | AUC: {res['auc']:.4f} | "
            f"Bosluk: {res['gap']:.2f}p | Stres: {res['stress_ok']}/{len(STRESS_URLS)} ({res['sec']:.1f} sn)\n"
        )

    print("=" * 84)
    print("1) GENEL METRİK KARŞILAŞTIRMASI (Kilitli 8.000 Test Seti — Soft_6 XGBoost)")
    print("=" * 84)
    print(f"{'Model':35s} | {'Acc':>6s} | {'F1':>6s} | {'MCC':>6s} | {'AUC':>6s} | {'Gap':>6s} | {'Stres':>6s}")
    print("-" * 84)
    for r in results:
        print(
            f"{r['mode'] + ' - ' + r['label']:35s} | {r['acc']:.4f} | {r['f1']:.4f} | "
            f"{r['mcc']:.4f} | {r['auc']:.4f} | {r['gap']:5.2f}p | {r['stress_ok']:2d}/{len(STRESS_URLS)}"
        )

    print("\n" + "=" * 84)
    print("2) SINIF BAZLI F1 KARŞILAŞTIRMASI")
    print("=" * 84)
    print(f"{'Model':35s} | {'benign':>8s} | {'defacem.':>8s} | {'malware':>8s} | {'phishing':>8s}")
    print("-" * 84)
    for r in results:
        pc = r["per_cls"]
        print(
            f"{r['mode'] + ' - ' + r['label']:35s} | {pc['benign']:8.4f} | "
            f"{pc['defacement']:8.4f} | {pc['malware']:8.4f} | {pc['phishing']:8.4f}"
        )

    print("\n" + "=" * 84)
    print("3) 25 KRİTİK URL KARŞILAŞTIRMASI (A vs B1 vs B2)")
    print("=" * 84)
    print(f"{'Beklenen':9s} | {'A (Ham)':15s} | {'B1 (.cc Maske)':15s} | {'B2 (TLD Yok)':15s} | URL")
    print("-" * 105)
    for i, (exp, url) in enumerate(STRESS_URLS):
        cols = []
        for r in results:
            ok, pred, _, risk = r["url_results"][i]
            tag = "OK" if ok else "XX"
            cols.append(f"{tag}:{pred[:5]:5s}({risk:4.0f})")
        print(f"{exp:9s} | {cols[0]:15s} | {cols[1]:15s} | {cols[2]:15s} | {url[:44]}")


if __name__ == "__main__":
    main()