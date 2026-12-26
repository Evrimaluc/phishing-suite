import re
from deep_translator import GoogleTranslator
from langdetect import DetectorFactory, LangDetectException, detect

# Deterministik dil tespiti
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


def translate_to_english_if_needed(text: str) -> dict:
    """
    Metin İngilizce değilse URL/e-posta yapılarını koruyarak İngilizceye çevirir.
    Çeviri başarısız olursa hata fırlatmaz, orijinal metni geri döndürür.
    """
    lang = detect_language(text)
    if lang == "en":
        return {
            "detected_lang": "en",
            "translated": False,
            "model_text": text,
            "translation_error": None,
        }

    # Çeviri sırasında URL ve e-postaların bozulmaması için yer tutucu kullan
    placeholders: dict[str, str] = {}

    def _mask(pattern: re.Pattern, prefix: str, src: str) -> str:
        def _repl(match):
            key = f" __{prefix}{len(placeholders)}__ "
            placeholders[key.strip()] = match.group(0)
            return key
        return pattern.sub(_repl, src)

    masked = _mask(URL_MASK_RE, "URL", text)
    masked = _mask(EMAIL_MASK_RE, "MAIL", masked)
    masked_chunk = masked[:MAX_TRANSLATE_CHARS]

    try:
        translated_text = GoogleTranslator(source="auto", target="en").translate(masked_chunk)
        if not translated_text:
            raise ValueError("Boş çeviri yanıtı")

        for key, original_val in placeholders.items():
            translated_text = translated_text.replace(key, original_val)

        return {
            "detected_lang": lang,
            "translated": True,
            "model_text": translated_text,
            "translation_error": None,
        }
    except Exception as exc:
        return {
            "detected_lang": lang,
            "translated": False,
            "model_text": text,
            "translation_error": str(exc),
        }