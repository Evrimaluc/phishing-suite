import math
import re
from collections import Counter
from urllib.parse import urlparse
import numpy as np


HOST_SUSPICIOUS_KEYWORDS = [
    "login", "signin", "verify", "account", "update", "secure", "banking",
    "bank", "confirm", "support", "service", "password", "credential",
    "wallet", "bonus", "free", "admin", "auth", "billing", "recover",
    "unlock", "validate", "security", "portal", "client", "webscr"
]

PATH_SUSPICIOUS_KEYWORDS = [
    "login", "signin", "verify", "account", "update", "confirm", "webscr",
    "cmd", "admin", "wp-content", "wp-includes", "wp-admin", "password",
    "credential", "wallet", ".exe", ".apk", ".zip", ".scr", ".php", "shell"
]

TARGET_BRANDS = {
    "paypal", "apple", "microsoft", "amazon", "ebay", "google", "facebook",
    "instagram", "netflix", "dropbox", "adobe", "linkedin", "yahoo", "icloud",
    "office365", "wellsfargo", "chase", "citibank", "hsbc", "steam",
    "whatsapp", "binance", "dhl", "fedex", "github", "wikipedia", "youtube",
    "twitter", "outlook", "stackoverflow", "python"
}

SHORTENER_DOMAINS = {
    "bit.ly", "goo.gl", "tinyurl.com", "ow.ly", "t.co", "is.gd",
    "buff.ly", "adf.ly", "bit.do", "mcaf.ee", "su.pr", "tiny.cc"
}

MULTI_PART_TLDS = {
    "gov.tr", "edu.tr", "com.tr", "org.tr", "net.tr", "bel.tr", "k12.tr", "av.tr", "pol.tr",
    "co.uk", "org.uk", "ac.uk", "gov.uk", "com.au", "net.au", "org.au", "gov.au", "edu.au",
    "com.br", "org.br", "gov.br", "co.jp", "ne.jp", "or.jp", "co.in", "com.cn",
    "com.mx", "com.sg", "com.tw", "co.kr", "co.za", "co.nz", "com.ar", "com.ua"
}

RESTRICTED_TLDS = {
    "gov", "edu", "mil",
    "gov.tr", "edu.tr", "bel.tr", "k12.tr", "pol.tr", "tsk.tr",
    "gov.uk", "ac.uk", "gov.au", "edu.au", "gov.br", "gov.in", "edu.cn"
}

IPV4_PATTERN = re.compile(r"(\d{1,3}\.){3}\d{1,3}")
PROTO_PATTERN = re.compile(r"^(?:https?|ftp)://", re.IGNORECASE)
WWW_PATTERN = re.compile(r"^www\.", re.IGNORECASE)
MD_LINK_PATTERN = re.compile(r"^\[.*?\]\((https?://[^)\s]+)\)$", re.IGNORECASE)

# 32 adet protokolsüz, www.-bağımsız, host/path ayrıştırılmış ve marka/punycode destekli lexical öznitelik
LEXICAL_FEATURE_NAMES = [
    "url_length", "hostname_length", "path_length", "query_length",
    "host_dot_count", "path_dot_count", "host_hyphen_count", "path_hyphen_count",
    "count_underscore", "count_slash", "count_question", "count_equal",
    "count_at", "count_ampersand", "count_percent", "digit_ratio",
    "host_digit_ratio", "letter_ratio", "uppercase_ratio", "special_char_ratio",
    "shannon_entropy", "host_entropy", "has_ip_address", "subdomain_count",
    "tld_length", "is_shortened", "is_restricted_tld",
    "host_suspicious_kw_count", "path_suspicious_kw_count",
    "brand_impersonation", "is_authentic_brand_sld", "has_punycode"
]


def shannon_entropy(text: str) -> float:
    if not text:
        return 0.0
    counts = Counter(text)
    length = len(text)
    return -sum((c / length) * math.log2(c / length) for c in counts.values())


def sanitize_raw_url(raw_url: str) -> str:
    """
    Kopyala-yapıştır sırasında URL'ye yapışabilen Markdown kalıplarını
    ('[metin](url)' veya 'url](url') ve baştaki/sondaki parantez/tırnakları temizler.
    """
    s = str(raw_url).strip()
    if not s:
        return s

    # Tam Markdown bağlantısı: [metin](https://...)
    md_match = MD_LINK_PATTERN.match(s)
    if md_match:
        s = md_match.group(1).strip()
    elif "](" in s:
        # Yarım kopyalanmış Markdown: https://a.com](https://a.com
        left, right = s.split("](", 1)
        left = left.lstrip("[(<\"' ")
        right = right.rstrip("])>\"' ")
        if left.lower().startswith(("http://", "https://", "ftp://")):
            s = left
        elif right.lower().startswith(("http://", "https://", "ftp://")):
            s = right
        else:
            s = left or right

    s = s.strip(" \t\r\n[]()<>\"',;")
    return s


def canonicalize_url_with_case(raw_url: str) -> tuple[str, str]:
    cleaned = sanitize_raw_url(raw_url)
    cleaned = PROTO_PATTERN.sub("", cleaned)
    cleaned = WWW_PATTERN.sub("", cleaned)
    cleaned = cleaned.rstrip("/")
    return cleaned.lower(), cleaned


def canonicalize_url(raw_url: str) -> str:
    return canonicalize_url_with_case(raw_url)[0]


def _safe_parse(canonical_lower: str):
    try:
        return urlparse("http://" + canonical_lower)
    except ValueError:
        # Kalan hatalı köşeli parantez (IPv6 parse hatası) varsa temizleyip yeniden ayrıştır
        fallback = canonical_lower.replace("[", "").replace("]", "")
        try:
            return urlparse("http://" + fallback)
        except ValueError:
            return urlparse("http://invalid-url")


def extract_hostname(raw_url: str) -> str:
    canonical_lower = canonicalize_url(raw_url)
    parsed = _safe_parse(canonical_lower)
    return WWW_PATTERN.sub("", (parsed.hostname or "").lower())


def has_subdomain_fast(canonical_url: str) -> bool:
    """
    670k+ kayıtlı veri setinde katmanlı örnekleme için hızlı alt alan adı kontrolü.
    _split_domain_parts ile birebir tutarlıdır.
    """
    s = str(canonical_url).strip().lower()
    host = s.split("/", 1)[0].split("?", 1)[0].split("@")[-1].split(":", 1)[0]
    host = WWW_PATTERN.sub("", host)
    if not host or IPV4_PATTERN.search(host):
        return False
    parts = [p for p in host.split(".") if p]
    if len(parts) < 3:
        return False
    if f"{parts[-2]}.{parts[-1]}" in MULTI_PART_TLDS:
        return len(parts) > 3
    return True


def _split_domain_parts(hostname: str) -> tuple[str, str, int]:
    parts = [p for p in hostname.split(".") if p]
    if len(parts) < 2:
        return (parts[0] if parts else ""), "", 0

    last_two = f"{parts[-2]}.{parts[-1]}"
    if len(parts) >= 3 and last_two in MULTI_PART_TLDS:
        tld = last_two
        sld = parts[-3]
        subdomain_count = max(len(parts) - 3, 0)
    else:
        tld = parts[-1]
        sld = parts[-2]
        subdomain_count = max(len(parts) - 2, 0)

    return sld, tld, subdomain_count


def extract_single_url_features(raw_url: str) -> tuple[list[float], list[str], dict]:
    """
    Tek bir URL'den 32 sayısal lexical öznitelik (protokol/www. önyargısız, host/path ayrı),
    okunabilir risk faktörleri ve arayüz özet sözlüğü çıkarır.
    """
    raw_str = sanitize_raw_url(raw_url)
    raw_lower = raw_str.lower()

    # Arayüz bilgilendirmesi için ham protokol durumu (ML özniteliği olarak KULLANILMAZ)
    has_https_ui = raw_lower.startswith("https://")
    explicit_http_ui = raw_lower.startswith("http://")

    canonical_lower, canonical_case = canonicalize_url_with_case(raw_str)
    parsed = _safe_parse(canonical_lower)

    hostname = WWW_PATTERN.sub("", (parsed.hostname or "").lower())
    path = (parsed.path or "").rstrip("/")
    query = parsed.query or ""
    path_and_query = f"{path}?{query}" if query else path

    url_len = len(canonical_lower)
    host_len = len(hostname)
    path_len = len(path)
    query_len = len(query)

    host_dot_count = hostname.count(".")
    path_dot_count = path_and_query.count(".")
    host_hyphen_count = hostname.count("-")
    path_hyphen_count = path_and_query.count("-")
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
    host_ent = shannon_entropy(hostname)

    has_ip = 1.0 if IPV4_PATTERN.search(hostname) else 0.0
    host_digits = sum(ch.isdigit() for ch in hostname)
    host_digit_ratio = host_digits / max(host_len, 1)

    if has_ip == 1.0:
        sld, tld, subdomain_count = hostname, "", 0
    else:
        sld, tld, subdomain_count = _split_domain_parts(hostname)

    tld_length = len(tld)
    is_shortened = 1.0 if hostname in SHORTENER_DOMAINS else 0.0
    is_restricted_tld = 1.0 if tld in RESTRICTED_TLDS else 0.0
    has_punycode = 1.0 if "xn--" in hostname else 0.0

    host_keywords = [kw for kw in HOST_SUSPICIOUS_KEYWORDS if kw in hostname]
    path_keywords = [kw for kw in PATH_SUSPICIOUS_KEYWORDS if kw in path_and_query]
    impersonated_brands = [
        b for b in TARGET_BRANDS if (b in hostname and sld != b)
    ]
    brand_impersonation = 1.0 if impersonated_brands else 0.0
    is_authentic_brand_sld = 1.0 if (sld in TARGET_BRANDS and brand_impersonation == 0.0) else 0.0

    features = [
        float(url_len), float(host_len), float(path_len), float(query_len),
        float(host_dot_count), float(path_dot_count), float(host_hyphen_count), float(path_hyphen_count),
        float(count_underscore), float(count_slash), float(count_question), float(count_equal),
        float(count_at), float(count_ampersand), float(count_percent), float(digit_ratio),
        float(host_digit_ratio), float(letter_ratio), float(uppercase_ratio), float(special_ratio),
        float(entropy), float(host_ent), has_ip, float(subdomain_count),
        float(tld_length), is_shortened, is_restricted_tld,
        float(len(host_keywords)), float(len(path_keywords)),
        brand_impersonation, is_authentic_brand_sld, has_punycode
    ]

    all_keywords = list(dict.fromkeys(impersonated_brands + host_keywords + path_keywords))

    risk_factors = []
    if has_ip == 1.0:
        risk_factors.append("Alan adı yerine doğrudan IP adresi kullanılıyor.")
    if has_punycode == 1.0:
        risk_factors.append("Alan adında Punycode (IDN/homograf) kodlaması ('xn--') tespit edildi.")
    if impersonated_brands:
        risk_factors.append(
            f"Olası marka taklidi: '{', '.join(impersonated_brands)}' ana alan adı dışında geçiyor."
        )
    if host_hyphen_count >= 2:
        risk_factors.append(f"Alan adında şüpheli tire kullanımı ({host_hyphen_count} adet).")
    if host_keywords and is_authentic_brand_sld == 0.0:
        risk_factors.append(f"Alan adında hassas güvenlik kelimeleri: {', '.join(host_keywords[:5])}.")
    if path_keywords:
        risk_factors.append(f"URL yolunda şüpheli ifadeler: {', '.join(path_keywords[:5])}.")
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

    summary = {
        "url_length": url_len,
        "hostname": hostname,
        "has_https": bool(has_https_ui),
        "shannon_entropy": round(entropy, 3),
        "subdomain_count": subdomain_count,
        "suspicious_keywords": all_keywords,
    }
    return features, risk_factors, summary


def extract_lexical_matrix(urls) -> np.ndarray:
    rows = [extract_single_url_features(u)[0] for u in urls]
    return np.asarray(rows, dtype=np.float32)