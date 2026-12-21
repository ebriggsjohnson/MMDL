"""Choose a dictionary and return HTML. Only fill.py decides whether to write it."""

import re
from html import unescape
from typing import Optional, Set

# Anki imports the add-on as a package. Running cli.py loads sibling files directly.
if __package__:
    from .convert import to_simplified, to_traditional
    from .formatter import format_macos_entry
    from .profiles import WHOLE_ENTRY, available_profiles, default_profile_id_for_dict
else:
    from convert import to_simplified, to_traditional
    from formatter import format_macos_entry
    from profiles import WHOLE_ENTRY, available_profiles, default_profile_id_for_dict


def field_word(html: str) -> str:
    """Read the same lookup text from an Anki field in the editor and bulk tool."""
    return unescape(re.sub(r"<[^>]+>", "", html or "")).strip()


def lookup_macos(word: str, macos_dict, parts: Set[str], dict_name: Optional[str],
                 profile: dict, *, partial: bool = False) -> str:
    """Look up and format one word. Only the command line accepts partial names."""
    if partial:
        macos_dict.select_dictionary(dict_name or None, partial=True)
    else:
        macos_dict.select_dictionary(dict_name or None)

    # Script conversion can lose distinctions. Retry the original spelling on a miss.
    conversion = profile.get("input_conversion", "none")
    if conversion == "simplified":
        query = to_simplified(word)
    elif conversion == "traditional":
        query = to_traditional(word)
    else:
        query = word

    raw = macos_dict.lookup(query)
    if not raw and query != word:
        query = word
        raw = macos_dict.lookup(word)

    return format_macos_entry(query, raw, parts, profile) if raw else ""


def run_connection(conn: dict, word: str, macos_dict,
                   cfg: Optional[dict] = None) -> str:
    """Apply one saved connection. A disabled or missing source yields no answer."""
    if not macos_dict:
        return ""
    dict_name = conn.get("dict_name")
    if not dict_name:
        return ""
    settings = (cfg or {}).get("dictionaries", {}).get(dict_name, {})
    if not settings.get("enabled", True):
        return ""
    if conn.get("profile") == "structured":
        from .structured_lookup import lookup
        return lookup(macos_dict, dict_name, word, set(conn.get("parts", [])),
                      conn.get("direction", ""))[0]

    # Older connections may leave the profile and parts in the dictionary settings.
    profile_id = conn.get("profile") or settings.get("profile")
    if not profile_id:
        profile_id = default_profile_id_for_dict(dict_name)
    profile = available_profiles(dict_name).get(profile_id, WHOLE_ENTRY)
    parts = set(conn.get("parts", settings.get("parts", ["definitions"])))
    if profile.get("whole_entry"):
        parts = {"definitions"}
    return lookup_macos(word, macos_dict, parts, dict_name, profile)
