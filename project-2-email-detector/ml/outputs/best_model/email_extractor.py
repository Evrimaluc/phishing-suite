import math
import re
from collections import Counter
import numpy as np
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS


ARCHIVE_STOP_WORDS = {
    "enron", "ect", "hou", "corp", "hpl", "hplno", "txu", "vince", "kaminski",
    "forwarded", "wrote", "mailto", "mailman", "unsubscribe", "yahoogroups",
    "egroups", "yahoo", "groups", "sponsor", "listinfo", "linguist", "university",
    "cnn", "georgia", "atlanta", "agreed", "receive", "privacy", "videos",
    "subject", "sender", "receiver", "date", "sent", "original", "message",
    "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday",
    "january", "february", "march", "april", "may", "june", "july", "august",
    "september", "october", "november", "december",
    "jan", "feb", "mar", "apr", "jun", "jul", "aug", "sep", "oct", "nov", "dec",
}
CUSTOM_STOP_WORDS = sorted(ENGLISH_STOP_WORDS.union(ARCHIVE_STOP_WORDS))

URGENCY_KEYWORDS = [
    "urgent", "immediately", "asap", "expire", "expired", "suspended", "suspend",
    "locked", "action required", "final notice", "within 24 hours", "limited time",
    "warning", "alert", "unauthorized", "unusual activity", "acil", "hemen", "askıya",
]

CREDENTIAL_KEYWORDS = [
    "password", "login", "log in", "sign in", "verify", "verification", "confirm",
    "account", "credential", "security check", "update your", "reset", "ssn", "pin",
    "otp", "şifre", "doğrula", "hesabınız", "giriş yap",
]

FINANCIAL_KEYWORDS = [
    "bank", "invoice", "payment", "wire transfer", "credit card", "paypal", "refund",
    "billing", "prize", "winner", "lottery", "million", "bitcoin", "crypto", "wallet",
    "gift card", "tax", "fatura", "ödeme", "kredi kartı", "kazandınız",
]

CTA_KEYWORDS = [
    "click here", "click below", "follow this link", "open attachment", "download",
    "verify now", "confirm now", "login now", "tıklayın", "bağlantıya",
]


def _compile_kw_patterns(keywords: list[str]) -> list[tuple[str, re.Pattern]]:
    return [(kw, re.compile(r"\b" + re.escape(kw) + r"\b", re.IGNORECASE)) for kw in keywords]


URGENCY_PATTERNS = _compile_kw_patterns(URGENCY_KEYWORDS)
CREDENTIAL_PATTERNS = _compile_kw_patterns(CREDENTIAL_KEYWORDS)
FINANCIAL_PATTERNS = _compile_kw_patterns(FINANCIAL_KEYWORDS)
CTA_PATTERNS = _compile_kw_patterns(CTA_KEYWORDS)

URL_PATTERN = re.compile(r"(https?://[^\s<>\"']+|www\.[^\s<>\"']+)", re.IGNORECASE)
IP_URL_PATTERN = re.compile(r"https?://(\d{1,3}\.){3}\d{1,3}", re.IGNORECASE)
HTML_TAG_PATTERN = re.compile(r"<(html|body|a|script|iframe|form|img|table|div)\b", re.IGNORECASE)
EMAIL_ADDR_PATTERN = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
SHORTENER_PATTERN = re.compile(
    r"\b(bit\.ly|tinyurl\.com|t\.co|goo\.gl|ow\.ly|is\.gd|tiny\.cc)\b", re.IGNORECASE
)

# ML modeline giren 9 uzunluktan bağımsız ve eğitim-canlı uyumlu yapısal öznitelik
STRUCTURAL_FEATURE_NAMES = [
    "avg_word_len",
    "digit_ratio",
    "shannon_entropy",
    "urgency_kw_count",
    "credential_kw_count",
    "financial_kw_count",
    "cta_kw_count",
    "total_phish_kw_count",
    "phish_kw_density",
]


def shannon_entropy(text: str) -> float:
    if not text:
        return 0.0
    counts = Counter(text)
    length = len(text)
    return -sum((c / length) * math.log2(c / length) for c in counts.values())


def _find_matched_keywords(text: str, patterns: list[tuple[str, re.Pattern]]) -> list[str]:
    return [kw for kw, pat in patterns if pat.search(text)]


def normalize_like_dataset(text: str) -> str:
    """
    Canlı e-postayı phishing_email.csv biçimiyle (küçük harf, noktalama/HTML yok)
    birebir hizalar; Training-Serving Skew oluşmasını engeller.
    """
    t = str(text or "")
    t = re.sub(r"<[^>]+>", " ", t)
    t = URL_PATTERN.sub(" ", t)
    t = EMAIL_ADDR_PATTERN.sub(" ", t)
    t = t.lower()
    t = re.sub(r"[^a-z0-9\s]", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def clean_text_for_tfidf(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"<[^>]+>", " ", t)
    t = URL_PATTERN.sub(" urltoken ", t)
    t = EMAIL_ADDR_PATTERN.sub(" emailtoken ", t)
    t = re.sub(r"\s+", " ", t).strip().lower()
    return t


def combine_subject_body(subject: str = "", body: str = "") -> str:
    subject = str(subject or "").strip()
    body = str(body or "").strip()
    if subject and body:
        return f"{subject}\n{body}"
    return subject or body


def _extract_ml_vector(raw_text: str) -> list[float]:
    norm_text = normalize_like_dataset(raw_text)
    char_count = len(norm_text)
    safe_chars = max(char_count, 1)
    words = norm_text.split()
    word_count = len(words)
    safe_words = max(word_count, 1)

    avg_word_len = sum(len(w) for w in words) / safe_words
    digit_count = sum(1 for c in norm_text if c.isdigit())
    digit_ratio = digit_count / safe_chars
    entropy = shannon_entropy(norm_text[:4000])

    urg_cnt = sum(1 for _, pat in URGENCY_PATTERNS if pat.search(norm_text))
    cred_cnt = sum(1 for _, pat in CREDENTIAL_PATTERNS if pat.search(norm_text))
    fin_cnt = sum(1 for _, pat in FINANCIAL_PATTERNS if pat.search(norm_text))
    cta_cnt = sum(1 for _, pat in CTA_PATTERNS if pat.search(norm_text))
    total_kw = urg_cnt + cred_cnt + fin_cnt + cta_cnt
    kw_density = (total_kw / safe_words) * 100.0

    return [
        float(avg_word_len),
        float(digit_ratio),
        float(entropy),
        float(urg_cnt),
        float(cred_cnt),
        float(fin_cnt),
        float(cta_cnt),
        float(total_kw),
        float(kw_density),
    ]


def extract_single_email_features(raw_text: str) -> tuple[list[float], list[str], dict]:
    """
    Canlı çıkarım ve test için:
    - ML modeline gidecek 9 uzunluktan bağımsız özniteliği,
    - Ham e-postadan çıkarılan açıklanabilir risk faktörlerini,
    - Arayüz özet metriklerini döndürür.
    """
    text = str(raw_text or "").strip()
    ml_features = _extract_ml_vector(text)

    words_raw = re.findall(r"\b\w+\b", text)
    safe_chars = max(len(text), 1)
    uppercase_ratio = sum(1 for c in text if c.isupper()) / safe_chars
    all_caps_words = sum(1 for w in words_raw if len(w) >= 3 and w.isupper())
    exclamation_count = text.count("!")

    urls_found = URL_PATTERN.findall(text)
    url_count = len(urls_found)
    has_ip_url = bool(IP_URL_PATTERN.search(text))
    has_shortener_url = bool(SHORTENER_PATTERN.search(text))
    html_tag_count = len(HTML_TAG_PATTERN.findall(text))

    found_urgency = _find_matched_keywords(text, URGENCY_PATTERNS)
    found_cred = _find_matched_keywords(text, CREDENTIAL_PATTERNS)
    found_fin = _find_matched_keywords(text, FINANCIAL_PATTERNS)
    found_cta = _find_matched_keywords(text, CTA_PATTERNS)
    all_found = found_urgency + found_cred + found_fin + found_cta

    risk_factors = []
    if has_ip_url:
        risk_factors.append("E-posta içinde doğrudan IP adresine yönlenen bağlantı tespit edildi.")
    if has_shortener_url:
        risk_factors.append("Hedefi gizleyen URL kısaltma bağlantısı (bit.ly vb.) içeriyor.")
    if url_count >= 2:
        risk_factors.append(f"Metin içinde birden fazla harici bağlantı bulunuyor ({url_count} adet).")
    if found_urgency:
        risk_factors.append(f"Aciliyet/baskı dili tespit edildi: {', '.join(found_urgency[:4])}.")
    if found_cred:
        risk_factors.append(f"Kimlik/hesap bilgisi talep eden ifadeler: {', '.join(found_cred[:4])}.")
    if found_fin:
        risk_factors.append(f"Finansal/ödül odaklı oltalama ifadeleri: {', '.join(found_fin[:4])}.")
    if found_cta:
        risk_factors.append(f"Yönlendirici eylem çağrısı tespit edildi: {', '.join(found_cta[:3])}.")
    if html_tag_count >= 2:
        risk_factors.append(f"Gömülü HTML/form etiketleri tespit edildi ({html_tag_count} adet).")
    if uppercase_ratio > 0.18 or all_caps_words >= 5:
        risk_factors.append("Dikkat çekmek için aşırı BÜYÜK HARF kullanımı var.")
    if exclamation_count >= 3:
        risk_factors.append(f"Aşırı ünlem işareti kullanımı ({exclamation_count} adet).")

    summary = {
        "char_count": len(text),
        "word_count": len(words_raw),
        "url_count": url_count,
        "urls_preview": urls_found[:5],
        "shannon_entropy": round(ml_features[2], 3),
        "suspicious_keyword_count": len(all_found),
        "matched_keywords": all_found[:8],
    }
    return ml_features, risk_factors, summary


def extract_structural_matrix(texts) -> np.ndarray:
    rows = [_extract_ml_vector(t) for t in texts]
    return np.asarray(rows, dtype=np.float32)