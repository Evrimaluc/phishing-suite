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

LEXICAL_FEATURE_NAMES = [
    "url_length", "hostname_length", "path_length", "query_length",
    "count_dot", "count_hyphen", "count_underscore", "count_slash",
    "count_question", "count_equal", "count_at", "count_ampersand",
    "count_percent", "count_digits", "digit_ratio", "letter_ratio",
    "uppercase_ratio", "special_char_ratio", "shannon_entropy",
    "has_ip_address", "has_https", "subdomain_count", "is_shortened",
    "suspicious_keyword_count", "tld_length"
]


def shannon_entropy(text: str) -> float:
    if not text:
        return 0.0
    counts = Counter(text)
    length = len(text)
    return -sum((c / length) * math.log2(c / length) for c in counts.values())


def normalize_url(url: str) -> str:
    url = str(url).strip()
    if not url.startswith(("http://", "https://", "ftp://")):
        return "http://" + url
    return url


def extract_single_url_features(raw_url: str) -> tuple[list[float], list[str], dict]:
    """
    Tek bir URL'den 25 sayısal lexical öznitelik, okunabilir risk faktörleri
    ve özet metrik sözlüğü çıkarır.
    """
    url_str = str(raw_url).strip()
    parsed = urlparse(normalize_url(url_str))
    hostname = parsed.hostname or ""
    path = parsed.path or ""
    query = parsed.query or ""

    url_len = len(url_str)
    host_len = len(hostname)
    path_len = len(path)
    query_len = len(query)

    count_dot = url_str.count(".")
    count_hyphen = url_str.count("-")
    count_underscore = url_str.count("_")
    count_slash = url_str.count("/")
    count_question = url_str.count("?")
    count_equal = url_str.count("=")
    count_at = url_str.count("@")
    count_ampersand = url_str.count("&")
    count_percent = url_str.count("%")

    count_digits = sum(ch.isdigit() for ch in url_str)
    count_letters = sum(ch.isalpha() for ch in url_str)
    count_upper = sum(ch.isupper() for ch in url_str)
    count_special = url_len - count_digits - count_letters

    safe_len = max(url_len, 1)
    digit_ratio = count_digits / safe_len
    letter_ratio = count_letters / safe_len
    uppercase_ratio = count_upper / safe_len
    special_ratio = count_special / safe_len
    entropy = shannon_entropy(url_str)

    has_ip = 1.0 if IPV4_PATTERN.search(hostname) else 0.0
    has_https = 1.0 if url_str.lower().startswith("https://") else 0.0

    host_parts = [p for p in hostname.split(".") if p]
    subdomain_count = max(len(host_parts) - 2, 0)
    tld_length = len(host_parts[-1]) if host_parts else 0
    is_shortened = 1.0 if hostname.lower() in SHORTENER_DOMAINS else 0.0

    url_lower = url_str.lower()
    found_keywords = [kw for kw in SUSPICIOUS_KEYWORDS if kw in url_lower]
    suspicious_kw_count = float(len(found_keywords))

    features = [
        float(url_len), float(host_len), float(path_len), float(query_len),
        float(count_dot), float(count_hyphen), float(count_underscore), float(count_slash),
        float(count_question), float(count_equal), float(count_at), float(count_ampersand),
        float(count_percent), float(count_digits), float(digit_ratio), float(letter_ratio),
        float(uppercase_ratio), float(special_ratio), float(entropy),
        has_ip, has_https, float(subdomain_count), is_shortened,
        suspicious_kw_count, float(tld_length)
    ]

    # Canlı uygulama için insan okunur risk faktörleri
    risk_factors = []
    if has_ip == 1.0:
        risk_factors.append("Alan adı yerine doğrudan IP adresi kullanılıyor.")
    if has_https == 0.0:
        risk_factors.append("URL güvenli HTTPS protokolü ile başlamıyor.")
    if url_len > 75:
        risk_factors.append(f"URL normalden uzun ({url_len} karakter).")
    if count_at > 0:
        risk_factors.append("URL içinde yönlendirme hilesi olabilecek '@' karakteri var.")
    if subdomain_count >= 3:
        risk_factors.append(f"Yüksek alt alan adı derinliği tespit edildi ({subdomain_count} subdomain).")
    if is_shortened == 1.0:
        risk_factors.append("Hedefi gizleyen URL kısaltma servisi tespit edildi.")
    if entropy >= 4.5:
        risk_factors.append(f"Yüksek karakter entropisi ({entropy:.2f}) — rastgele/karmaşık yapı.")
    if found_keywords:
        risk_factors.append(f"Şüpheli anahtar kelimeler: {', '.join(found_keywords[:5])}.")
    if count_hyphen >= 4:
        risk_factors.append(f"Alan adı/yolda aşırı tire kullanımı ({count_hyphen} adet).")

    summary = {
        "url_length": url_len,
        "hostname": hostname,
        "has_https": bool(has_https),
        "shannon_entropy": round(entropy, 3),
        "subdomain_count": subdomain_count,
        "suspicious_keywords": found_keywords,
    }
    return features, risk_factors, summary


def extract_lexical_matrix(urls) -> np.ndarray:
    rows = [extract_single_url_features(u)[0] for u in urls]
    return np.asarray(rows, dtype=np.float32)