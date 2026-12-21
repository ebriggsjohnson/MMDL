"""Read installed dictionary metadata without guessing from a parser preset."""
from pathlib import Path
import plistlib


LANGUAGES = {
    "ar": "Arabic", "ca": "Catalan", "cs": "Czech", "da": "Danish",
    "de": "German", "el": "Greek", "en": "English", "es": "Spanish",
    "fi": "Finnish", "fr": "French", "he": "Hebrew", "hi": "Hindi",
    "hr": "Croatian", "hu": "Hungarian", "id": "Indonesian", "it": "Italian",
    "ja": "Japanese", "ko": "Korean", "ms": "Malay", "nl": "Dutch",
    "no": "Norwegian", "nb": "Norwegian", "pl": "Polish", "pt": "Portuguese",
    "ro": "Romanian", "ru": "Russian", "sk": "Slovak", "sv": "Swedish",
    "th": "Thai", "tr": "Turkish", "uk": "Ukrainian", "vi": "Vietnamese",
    "zh": "Chinese", "yue": "Cantonese", "as": "Assamese", "bg": "Bulgarian",
    "bn": "Bengali", "gu": "Gujarati", "kk": "Kazakh", "kn": "Kannada",
    "ml": "Malayalam", "mr": "Marathi", "ne": "Nepali", "or": "Odia",
    "pa": "Punjabi", "sa": "Sanskrit", "ta": "Tamil", "te": "Telugu", "ur": "Urdu",
}


def language_name(code):
    """Keep unknown codes visible; do not invent metadata."""
    normalized = code.replace("-", "_")
    language = normalized.split("_")[0].lower()
    if language == "zh":
        if "Hans" in normalized or normalized in ("zh_CN", "zh_SG"):
            return "Chinese (Simplified)"
        if "Hant" in normalized or normalized in ("zh_TW", "zh_HK", "zh_MO"):
            return "Chinese (Traditional)"
    return LANGUAGES.get(language, code)


def read_dictionary_metadata(bundle_path):
    """Return metadata only when a bundle has nonempty local entry data.

    Catalogue placeholders can have an Info.plist without the actual entry
    database. A Wikipedia service is also not an offline dictionary.
    """
    bundle = Path(bundle_path)
    body = bundle / "Contents" / "Resources" / "Body.data"
    try:
        localized = body.parent.glob("*.lproj/Body.data")
        if not (body.is_file() and body.stat().st_size) and not any(
                path.is_file() and path.stat().st_size for path in localized):
            return None
        with (bundle / "Contents" / "Info.plist").open("rb") as stream:
            metadata = plistlib.load(stream)
    except (OSError, ValueError, plistlib.InvalidFileException):
        return None

    languages = []
    codes = [metadata.get("DCSDictionaryPrimaryLanguage")]
    for pair in metadata.get("DCSDictionaryLanguages", []):
        codes.extend([pair.get("DCSDictionaryIndexLanguage"),
                      pair.get("DCSDictionaryDescriptionLanguage")])
    for code in codes:
        if isinstance(code, str) and code:
            name = language_name(code)
            if name not in languages:
                languages.append(name)
    return {"bundle_id": metadata.get("CFBundleIdentifier", ""),
            "language": " / ".join(languages) or "Not provided by dictionary",
            "path": str(bundle)}


# A flag is a visual cue only. Use the language name for filtering.
# Several regions can share a language and several languages share a flag.
LANGUAGE_HINTS = {
    "Arabic": ("🇪🇬 🇸🇦", "كتاب"), "Assamese": ("🇮🇳", "ঘৰ"),
    "Bengali": ("🇧🇩 🇮🇳", "বই"), "Bulgarian": ("🇧🇬", "книга"),
    "Cantonese": ("🇭🇰", "水"), "Catalan": ("🇦🇩 🇪🇸", "casa"),
    "Chinese (Simplified)": ("🇨🇳 🇸🇬", "学习"), "Chinese (Traditional)": ("🇹🇼 🇭🇰", "學習"),
    "Croatian": ("🇭🇷", "voda"), "Czech": ("🇨🇿", "voda"), "Danish": ("🇩🇰", "vand"),
    "Dutch": ("🇳🇱 🇧🇪", "water"), "English": ("🇬🇧 🇺🇸", "book"),
    "Finnish": ("🇫🇮", "vesi"), "French": ("🇫🇷 🇨🇦", "eau"),
    "German": ("🇩🇪 🇦🇹", "Wasser"), "Greek": ("🇬🇷", "νερό"),
    "Gujarati": ("🇮🇳", "પાણી"), "Hebrew": ("🇮🇱", "מים"), "Hindi": ("🇮🇳", "पानी"),
    "Hungarian": ("🇭🇺", "víz"), "Indonesian": ("🇮🇩", "air"),
    "Italian": ("🇮🇹 🇨🇭", "acqua"), "Japanese": ("🇯🇵", "水"),
    "Kannada": ("🇮🇳", "ನೀರು"), "Kazakh": ("🇰🇿", "су"), "Korean": ("🇰🇷", "물"),
    "Malay": ("🇲🇾 🇸🇬", "air"), "Malayalam": ("🇮🇳", "വെള്ളം"),
    "Marathi": ("🇮🇳", "पाणी"), "Nepali": ("🇳🇵", "पानी"),
    "Norwegian": ("🇳🇴", "vann"), "Odia": ("🇮🇳", "ପାଣି"), "Polish": ("🇵🇱", "woda"),
    "Portuguese": ("🇧🇷 🇵🇹", "água"), "Punjabi": ("🇮🇳 🇵🇰", "ਪਾਣੀ"),
    "Romanian": ("🇷🇴", "apă"), "Russian": ("🇷🇺", "вода"), "Sanskrit": ("🇮🇳", "जल"),
    "Slovak": ("🇸🇰", "voda"), "Spanish": ("🇪🇸 🇲🇽", "agua"),
    "Swedish": ("🇸🇪", "vatten"), "Tamil": ("🇮🇳 🇱🇰", "நீர்"),
    "Telugu": ("🇮🇳", "నీరు"), "Thai": ("🇹🇭", "น้ำ"), "Turkish": ("🇹🇷", "su"),
    "Ukrainian": ("🇺🇦", "вода"), "Urdu": ("🇵🇰 🇮🇳", "پانی"),
    "Vietnamese": ("🇻🇳", "nước"),
}


def language_choices(details, settings):
    """Group enabled sources by reported language pairs for preview, without inferring direction."""
    choices = {}
    for item in dictionary_catalog(details):
        name = item["name"]
        if not settings.get(name, {}).get("enabled", True):
            continue
        languages = item["language"].split(" / ")
        for source in languages:
            if source not in LANGUAGE_HINTS:
                continue
            for target in [lang for lang in languages if lang != source] or [source]:
                choices.setdefault(source, {}).setdefault(target, []).append(name)
    return choices


def suggest_fields(names):
    def find(options):
        return next((name for key in options for name in names if name.casefold() == key), None)
    source = find(("word", "expression", "vocabulary", "term", "front"))
    target = find(("definition", "meaning", "translation", "answer", "back"))
    return source, target


# Editorial order for learners. Other languages follow alphabetically.
_PRIORITY = ("Spanish", "French", "Japanese", "Chinese (Simplified)",
             "Chinese (Traditional)", "Chinese", "German", "Korean", "Italian",
             "Portuguese", "English", "Russian", "Arabic")


def language_order(name):
    return (_PRIORITY.index(name) if name in _PRIORITY else len(_PRIORITY), name.casefold())


def display_languages(item):
    languages = item["language"].split(" / ")
    if languages == ["Not provided by dictionary"]:
        return []
    # English translations belong with the language being learned.
    return sorted(languages, key=lambda lang: (lang == "English", language_order(lang)))


def dictionary_catalog(details):
    """User-facing sources only. Keep the full offline inventory for diagnostics."""
    def order(item):
        languages = display_languages(item)
        kind = 0 if len(languages) > 1 and "English" in languages else 1 if len(languages) == 1 else 2
        return (not languages, language_order(languages[0] if languages else ""),
                kind, item["name"].casefold())

    return sorted((item for item in details
                   if item.get("bundle_id") != "com.apple.dictionary.AppleDictionary"
                   and item["name"] != "Apple Dictionary"), key=order)
