"""Render selected parts or a complete entry as HTML.

Use inline styles so installation never needs to edit a user's card templates.
Dictionary text is data. Escape it before inserting it into markup.
"""

from html import escape
from typing import List, Set
from unicodedata import numeric

if __package__:
    from .entry_parser import ParsedEntry, parse_entry
    from .profiles import CHINESE_SAMPLE
else:
    from entry_parser import ParsedEntry, parse_entry
    from profiles import CHINESE_SAMPLE


def _render_senses(senses, parts, lettered=False):
    html = []
    children = {i: _render_senses(s.subsenses, parts, True)
                for i, s in enumerate(senses, 1) if getattr(s, "subsenses", None)}
    # The senses. A single sense is rendered bare; multiple senses become a
    # numbered <ol> list.
    visible_senses = [(i, sense) for i, sense in enumerate(senses, 1)
                      if ("pos" in parts and sense.pos)
                      or ("definitions" in parts and sense.definition)
                      or ("examples" in parts and sense.examples)
                      or children.get(i)]
    if visible_senses:
        use_list = lettered or len(senses) > 1
        if use_list:
            kind = ' type="a"' if lettered else ""
            html.append(f'<ol{kind} style="margin:0.3em 0; padding-left:1.5em;">')
        next_number = 1
        for position, sense in visible_senses:
            if use_list:
                # Filtering out a sense must not renumber later examples or labels.
                marker = sense.number
                number = int(numeric(marker)) if len(marker) == 1 and "①" <= marker <= "⑳" else position
                html.append("<li>" if number == next_number else f'<li value="{number}">')
                next_number = number + 1

            if "pos" in parts and sense.pos:
                html.append(
                    f'<span class="pos" style="color:#2a7ae2; font-size:0.85em; '
                    f'margin-right:0.3em;">[{escape(sense.pos)}]</span>'
                )

            if "definitions" in parts and sense.definition:
                html.append(f'<span class="def">{escape(sense.definition)}</span>')

            if "examples" in parts and sense.examples:
                ex_html = " &#x7C; ".join(
                    f'<span style="color:#666;">{escape(ex)}</span>'
                    for ex in sense.examples
                )
                html.append(
                    f'<div class="examples" style="margin-top:0.15em; '
                    f'font-size:0.9em; color:#555;">{ex_html}</div>'
                )

            if children.get(position):
                html.extend(children[position])
            if use_list:
                html.append("</li>")
        if use_list:
            html.append("</ol>")

    return html


def render_entry(entry: ParsedEntry, parts: Set[str], profile: dict) -> str:
    """
    Render a ParsedEntry as HTML, including only the parts the user picked.

    Args:
        entry:   what entry_parser.parse_entry produced
        parts:   set of part names to include, e.g. {"pos", "definitions"}
                 (the valid names for a profile come from
                 profiles.profile_parts)
        profile: the profile that parsed this entry — needed here to know
                 what the pronunciation part is called and how to label
                 the extra sections

    Returns an HTML string, or "" if nothing matched.
    """
    if not parts:
        return ""
    html: List[str] = []

    # Use the profile's part name as the CSS class so templates can target it.
    pron_part = profile.get("pronunciation_part", "pronunciation")
    if pron_part in parts and entry.pronunciation:
        html.append(
            f'<span class="{escape(pron_part)}" style="color:#888; font-style:italic;">'
            f'{escape(entry.pronunciation)}</span>'
        )

    html.extend(_render_senses(entry.senses, parts))
    if "variants" in parts and profile.get("chinese_fields"):
        for i, sense in enumerate(entry.senses, 1):
            alternative = entry.sections.get("alternate_after_" + str(i))
            if alternative:
                html.append(f'<div class="variants">{escape(sense.number + alternative)}</div>')
    for part, label in profile.get("chinese_fields", {}).items():
        if part in parts and entry.sections.get(part):
            value = escape(entry.sections[part])
            html.append(f'<div class="{escape(part)}">{escape(label)}：{value}</div>')

    # Extra sections (usage notes, etymology, …). We walk the profile's
    # section rules — not entry.sections directly — to keep the profile's
    # ordering and to reuse the marker text as the visible label.
    for marker, part_name in (profile.get("sections") or {}).items():
        text = entry.sections.get(part_name, "")
        if part_name in parts and text:
            html.append(
                f'<div class="{escape(part_name)}" style="margin-top:0.4em; '
                f'font-size:0.85em; color:#888; border-top:1px solid #eee; '
                f'padding-top:0.3em;">{escape(marker)}：{escape(text)}</div>'
            )

    return "\n".join(html)


def format_macos_entry(headword: str, raw_text: str, parts: Set[str],
                       profile: dict = None) -> str:
    """
    Parse + render a raw macOS dictionary entry in one call.

    This is the single entry point used by lookup.py, cli.py and the tests.
    When no profile is given it uses the built-in Chinese sample profile,
    which is exactly what this add-on did before profiles existed.

    Args:
        headword: the word being looked up
        raw_text: raw text from DCSCopyTextDefinition
        parts:    set of part names to include
        profile:  parsing rules (see profiles.py); None = Chinese sample

    Returns:
        HTML string, or "" if raw_text is empty/None
    """
    if not raw_text:
        return ""
    if profile is None:
        profile = CHINESE_SAMPLE
    if profile.get("formatted"):
        if __package__:
            from .formatted_entry import formatted_entry
        else:
            from formatted_entry import formatted_entry
        return formatted_entry(headword, raw_text, compact=profile.get("compact", False)) if parts else ""
    entry = parse_entry(headword, raw_text, profile)
    return render_entry(entry, parts, profile)
