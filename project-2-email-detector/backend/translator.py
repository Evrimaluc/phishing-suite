import json
import re
import urllib.parse
import urllib.request
from deep_translator import GoogleTranslator
from langdetect import DetectorFactory, LangDetectException, detect

DetectorFactory.seed = 0

URL_MASK_RE = re.compile(r"(https?://[^\s<>\"']+|www\.[^\s<>\"']+)", re.IGNORECASE)
EMAIL_MASK_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
MAX_TRANSLATE_CHARS = 4500


def detect_language(text: str) -> str:
    cleaned = URL_MASK_RE.sub(" ", text or "")
    cleaned = EMAIL_MASK_RE.sub(" ", cleaned).strip()
    if len(cleaned) < 12:
        return "en"
    try:
        return detect(cleaned[:1500])
    except LangDetectException:
        return "en"


def _translate_via_gtx(text: str, source_lang: str = "auto") -> str:
    params = urllib.parse.urlencode({
        "client": "gtx",
        "sl": source_lang,
        "tl": "en",
        "dt": "t",
        "q": text,
    })
    url = f"https://translate.googleapis.com/translate_a/single?{params}"
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0"},
    )
    with urllib.request.urlopen(req, timeout=5) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    parts = [seg[0] for seg in payload[0] if seg and seg[0]]
    translated = "".join(parts).strip()
    if not translated:
        raise ValueError("GTX boş çeviri döndürdü")
    return translated


def translate_to_english_if_needed(text: str) -> dict:
    lang = detect_language(text)
    if lang == "en":
        return {
            "detected_lang": "en",
            "translated": False,
            "model_text": text,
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

    errors = []
    translated_text = None

    # 1) Birincil: Google GTX JSON API (hızlı ve kararlı)
    try:
        translated_text = _translate_via_gtx(chunk, source_lang=lang)
    except Exception as exc:
        errors.append(f"gtx:{exc}")

    # 2) Yedek: deep-translator
    if not translated_text:
        try:
            translated_text = GoogleTranslator(source="auto", target="en").translate(chunk)
        except Exception as exc:
            errors.append(f"deep_translator:{exc}")

    if not translated_text:
        return {
            "detected_lang": lang,
            "translated": False,
            "model_text": text,
            "translation_error": " | ".join(errors),
        }

    for token, original_val in placeholders.items():
        translated_text = re.sub(re.escape(token), lambda _: original_val, translated_text, flags=re.IGNORECASE)

    return {
        "detected_lang": lang,
        "translated": True,
        "model_text": translated_text,
        "translation_error": None,
    }