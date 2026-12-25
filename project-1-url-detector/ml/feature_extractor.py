import math
import re
from collections import Counter
from urllib.parse import urlparse
import numpy as np


SUSPICIOUS_KEYWORDS = [
    "login", "signin", "verify", "account", "update", "secure", "banking",
    "bank", "confirm", "paypal", "ebay", "amazon", "apple", "microsoft",
    "support", "service", "password", "credential", "wallet", "bonus",
    "free", "admin", "webscr", "cmd", "wp-content", "wp-includes"
]

SHORTENER_DOMAINS = {
    "bit.ly", "goo.gl", "tinyurl.com", "ow.ly", "t.co", "is.gd",
    "buff.ly", "adf.ly", "bit.do", "mcaf.ee", "su.pr", "tiny.cc"
}

IPV4_PATTERN = re.compile(r"(\d{1,3}\.){3}\d{1,3}")
PROTO_PATTERN = re.compile(r"^(?:https?|ftp)://", re.IGNORECASE)
WWW_PATTERN = re.compile(r"^www\.", re.IGNORECASE)

# 25 adet protokolden ve 'www.' yanlılığından arındırılmış lexical öznitelik
LEXICAL_FEATURE_NAMES = [
    "url_length", "hostname_length", "path_length", "query_length",
    "count_dot", "count_hyphen", "count_underscore", "count_slash",
    "count_question", "count_equal", "count_at", "count_ampersand",
    "count_percent", "count_digits", "digit_ratio", "letter_ratio",
    "uppercase_ratio", "special_char_ratio", "shannon_entropy",
    "has_ip_address", "host_digit_ratio", "subdomain_count", "is_shortened",
    "suspicious_keyword_count", "tld_length"
]


def shannon_entropy(text: str) -> float:
    if not text:
        return 0.0
    counts = Counter(text)
    length = len(text)
    return -sum((c / length) * math.log2(c / length) for c in counts.values())


def canonicalize_url_with_case(raw_url: str) -> tuple[str, str]:
    """
    Veri setindeki protokol (http/https/ftp) ve 'www.' toplama yanlılığını gidermek için
    URL'yi kanonik forma çevirir.
    Dönüş: (küçük_harf_kanonik_url, büyük_küçük_harf_korunmuş_kanonik_url)
    """
    cleaned = str(raw_url).strip()
    cleaned = PROTO_PATTERN.sub("", cleaned)
    cleaned = WWW_PATTERN.sub("", cleaned)
    cleaned = cleaned.rstrip("/")
    return cleaned.lower(), cleaned


def canonicalize_url(raw_url: str) -> str:
    """TF-IDF ve tekilleştirme için küçük harfli kanonik URL döndürür."""
    return canonicalize_url_with_case(raw_url)[0]


def _safe_parse(canonical_lower: str):
    try:
        return urlparse("http://" + canonical_lower)
    except ValueError:
        return urlparse("http://invalid-url")


def extract_single_url_features(raw_url: str) -> tuple[list[float], list[str], dict]:
    """
    Tek bir URL'den 25 sayısal lexical öznitelik (protokol ve www. önyargısız),
    okunabilir risk faktörleri ve arayüz özet sözlüğü çıkarır.
    """
    raw_str = str(raw_url).strip()
    raw_lower = raw_str.lower()

    # Arayüz bilgilendirmesi için ham protokol durumu (ML özniteliği olarak KULLANILMAZ)
    has_https_ui = raw_lower.startswith("https://")
    explicit_http_ui = raw_lower.startswith("http://")

    # Tüm ML öznitelikleri protokolden ve www.'den arındırılmış kanonik URL üzerinden hesaplanır
    canonical_lower, canonical_case = canonicalize_url_with_case(raw_str)
    parsed = _safe_parse(canonical_lower)

    hostname = (parsed.hostname or "").lower()
    hostname = WWW_PATTERN.sub("", hostname)
    path = (parsed.path or "").rstrip("/")
    query = parsed.query or ""

    url_len = len(canonical_lower)
    host_len = len(hostname)
    path_len = len(path)
    query_len = len(query)

    count_dot = canonical_lower.count(".")
    count_hyphen = canonical_lower.count("-")
    count_underscore = canonical_lower.count("_")
    count_slash = canonical_lower.count("/")
    count_question = canonical_lower.count("?")
    count_equal = canonical_lower.count("=")
    count_at = canonical_lower.count("@")
    count_ampersand = canonical_lower.count("&")
    count_percent = canonical_lower.count("%")

    count_digits = sum(ch.isdigit() for ch in canonical_lower)
    count_letters = sum(ch.isalpha() for ch in canonical_lower)
    count_upper = sum(ch.isupper() for ch in canonical_case)
    count_special = url_len - count_digits - count_letters

    safe_len = max(url_len, 1)
    digit_ratio = count_digits / safe_len
    letter_ratio = count_letters / safe_len
    uppercase_ratio = count_upper / safe_len
    special_ratio = count_special / safe_len
    entropy = shannon_entropy(canonical_lower)

    has_ip = 1.0 if IPV4_PATTERN.search(hostname) else 0.0
    host_digits = sum(ch.isdigit() for ch in hostname)
    host_digit_ratio = host_digits / max(host_len, 1)

    host_parts = [p for p in hostname.split(".") if p]
    subdomain_count = max(len(host_parts) - 2, 0)
    tld_length = len(host_parts[-1]) if host_parts else 0
    is_shortened = 1.0 if hostname in SHORTENER_DOMAINS else 0.0

    found_keywords = [kw for kw in SUSPICIOUS_KEYWORDS if kw in canonical_lower]
    suspicious_kw_count = float(len(found_keywords))

    features = [
        float(url_len), float(host_len), float(path_len), float(query_len),
        float(count_dot), float(count_hyphen), float(count_underscore), float(count_slash),
        float(count_question), float(count_equal), float(count_at), float(count_ampersand),
        float(count_percent), float(count_digits), float(digit_ratio), float(letter_ratio),
        float(uppercase_ratio), float(special_ratio), float(entropy),
        has_ip, float(host_digit_ratio), float(subdomain_count), is_shortened,
        suspicious_kw_count, float(tld_length)
    ]

    # Canlı uygulama için insan okunur risk faktörleri
    risk_factors = []
    if has_ip == 1.0:
        risk_factors.append("Alan adı yerine doğrudan IP adresi kullanılıyor.")
    if explicit_http_ui:
        risk_factors.append("Bağlantı şifresiz HTTP protokolü ile başlıyor (bilgilendirme).")
    if url_len > 75:
        risk_factors.append(f"URL normalden uzun ({url_len} karakter).")
    if count_at > 0:
        risk_factors.append("URL içinde yönlendirme hilesi olabilecek '@' karakteri var.")
    if subdomain_count >= 3:
        risk_factors.append(f"Yüksek alt alan adı derinliği tespit edildi ({subdomain_count} subdomain).")
    if is_shortened == 1.0:
        risk_factors.append("Hedefi gizleyen URL kısaltma servisi tespit edildi.")
    if host_digit_ratio >= 0.30 and has_ip == 0.0:
        risk_factors.append(f"Alan adında yüksek rakam oranı (%{host_digit_ratio * 100:.0f}) tespit edildi.")
    if entropy >= 4.5:
        risk_factors.append(f"Yüksek karakter entropisi ({entropy:.2f}) — rastgele/karmaşık yapı.")
    if found_keywords:
        risk_factors.append(f"Şüpheli anahtar kelimeler: {', '.join(found_keywords[:5])}.")
    if count_hyphen >= 4:
        risk_factors.append(f"Alan adı/yolda aşırı tire kullanımı ({count_hyphen} adet).")

    summary = {
        "url_length": url_len,
        "hostname": hostname,
        "has_https": bool(has_https_ui),
        "shannon_entropy": round(entropy, 3),
        "subdomain_count": subdomain_count,
        "suspicious_keywords": found_keywords,
    }
    return features, risk_factors, summary


def extract_lexical_matrix(urls) -> np.ndarray:
    rows = [extract_single_url_features(u)[0] for u in urls]
    return np.asarray(rows, dtype=np.float32)