import json
import re
import urllib.parse
import urllib.request
from functools import lru_cache
from deep_translator import GoogleTranslator
from langdetect import DetectorFactory, LangDetectException, detect

DetectorFactory.seed = 0

URL_MASK_RE = re.compile(r"(https?://[^\s<>\"']+|www\.[^\s<>\"']+)", re.IGNORECASE)
EMAIL_MASK_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
TOKEN_RE = re.compile(r"\b(?:URL|MAIL)TOKEN\d+X\b", re.IGNORECASE)
TR_SPECIAL_CHARS = set("ğşçıöüĞŞÇİÖÜ")
MAX_TRANSLATE_CHARS = 4000


def detect_language(text: str) -> str:
    cleaned = URL_MASK_RE.sub(" ", text or "")
    cleaned = EMAIL_MASK_RE.sub(" ", cleaned)
    cleaned = TOKEN_RE.sub(" ", cleaned).strip()
    if len(cleaned) < 12:
        return "en"
    # Türkçe özel karakter yoğunluğu belirginse deterministik olarak 'tr' döndür
    tr_hits = sum(1 for ch in cleaned if ch in TR_SPECIAL_CHARS)
    if tr_hits >= 2:
        return "tr"
    try:
        return detect(cleaned[:1500])
    except LangDetectException:
        return "en"


def _strip_tokens(text: str) -> str:
    return re.sub(r"\s+", " ", TOKEN_RE.sub(" ", text or "")).strip()


def _is_valid_english_translation(src: str, dst: str, src_lang: str) -> bool:
    """Çevirinin sessizce orijinal metni geri döndürmediğini doğrular."""
    if not dst or not dst.strip():
        return False
    if "MYMEMORY WARNING" in dst.upper():
        return False

    s_clean = _strip_tokens(src)
    d_clean = _strip_tokens(dst)
    if not d_clean or d_clean.lower() == s_clean.lower():
        return False

    s_words = set(re.findall(r"\w+", s_clean.lower()))
    d_words = set(re.findall(r"\w+", d_clean.lower()))
    if len(s_words) >= 4:
        overlap = len(s_words & d_words) / len(s_words)
        if overlap >= 0.80:
            return False

    if src_lang == "tr":
        tr_chars = sum(1 for ch in d_clean if ch in TR_SPECIAL_CHARS)
        if tr_chars >= 3:
            return False

    if len(d_clean) >= 30:
        try:
            if detect(d_clean[:800]) == src_lang:
                return False
        except LangDetectException:
            pass

    return True


def _translate_via_gtx(text: str, source_lang: str) -> str:
    params = urllib.parse.urlencode({
        "client": "gtx",
        "sl": source_lang,
        "tl": "en",
        "dt": "t",
        "q": text,
    })
    url = f"https://translate.googleapis.com/translate_a/single?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=5) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    parts = [seg[0] for seg in payload[0] if seg and seg[0]]
    return "".join(parts).strip()


def _split_chunks(text: str, max_len: int = 440) -> list[str]:
    if len(text) <= max_len:
        return [text]
    sentences = re.split(r"(?<=[.!?\n])\s+", text)
    chunks, buf = [], ""
    for s in sentences:
        if len(s) > max_len:
            if buf:
                chunks.append(buf)
                buf = ""
            for i in range(0, len(s), max_len):
                chunks.append(s[i : i + max_len])
        elif len(buf) + len(s) + 1 <= max_len:
            buf = f"{buf} {s}".strip()
        else:
            if buf:
                chunks.append(buf)
            buf = s
    if buf:
        chunks.append(buf)
    return chunks


def _translate_via_mymemory(text: str, source_lang: str) -> str:
    """Google'dan tamamen bağımsız ücretsiz REST çeviri sağlayıcısı."""
    lang_code = source_lang.split("-")[0].lower() if source_lang else "tr"
    translated_parts = []
    for part in _split_chunks(text, max_len=440):
        params = urllib.parse.urlencode({
            "q": part,
            "langpair": f"{lang_code}|en",
        })
        url = f"https://api.mymemory.translated.net/get?{params}"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=6) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        if int(payload.get("responseStatus", 0)) != 200:
            raise ValueError(f"MyMemory HTTP {payload.get('responseStatus')}")
        seg = (payload.get("responseData") or {}).get("translatedText", "").strip()
        if not seg:
            raise ValueError("MyMemory boş yanıt döndürdü")
        translated_parts.append(seg)
    return " ".join(translated_parts).strip()


def _translate_via_deep_translator(text: str, source_lang: str) -> str:
    src = source_lang.split("-")[0].lower() if source_lang else "auto"
    return (GoogleTranslator(source=src, target="en").translate(text) or "").strip()


@lru_cache(maxsize=512)
def _cached_translate(masked_chunk: str, source_lang: str) -> tuple[str | None, str | None, str | None]:
    """(translated_text, provider_name, error_summary)"""
    errors = []
    providers = [
        ("google_gtx", _translate_via_gtx),
        ("mymemory", _translate_via_mymemory),
        ("deep_translator", _translate_via_deep_translator),
    ]
    for name, fn in providers:
        try:
            candidate = fn(masked_chunk, source_lang)
            if _is_valid_english_translation(masked_chunk, candidate, source_lang):
                return candidate, name, None
            errors.append(f"{name}:untranslated_echo")
        except Exception as exc:
            errors.append(f"{name}:{exc}")
    return None, None, " | ".join(errors)


def translate_to_english_if_needed(text: str) -> dict:
    lang = detect_language(text)
    if lang == "en":
        return {
            "detected_lang": "en",
            "translated": False,
            "provider": "none",
            "model_text": text,
            "translated_preview": None,
            "translation_error": None,
        }

    placeholders: dict[str, str] = {}

    def _mask(pattern: re.Pattern, prefix: str, src: str) -> str:
        def _repl(match):
            token = f"{prefix}TOKEN{len(placeholders)}X"
            placeholders[token] = match.group(0)
            return f" {token} "
        return pattern.sub(_repl, src)

    masked = _mask(URL_MASK_RE, "URL", text)
    masked = _mask(EMAIL_MASK_RE, "MAIL", masked)
    chunk = masked[:MAX_TRANSLATE_CHARS]

    translated_text, provider, err_msg = _cached_translate(chunk, lang)
    if not translated_text:
        return {
            "detected_lang": lang,
            "translated": False,
            "provider": None,
            "model_text": text,
            "translated_preview": None,
            "translation_error": err_msg,
        }

    for token, original_val in placeholders.items():
        translated_text = re.sub(
            re.escape(token), lambda _: original_val, translated_text, flags=re.IGNORECASE
        )

    return {
        "detected_lang": lang,
        "translated": True,
        "provider": provider,
        "model_text": translated_text,
        "translated_preview": translated_text[:120],
        "translation_error": None,
    }