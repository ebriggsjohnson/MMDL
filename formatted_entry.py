"""Style a single DictionaryServices result without requiring a known XML layout."""
from html import escape
import re

# Only insert presentation markup. Every original character goes through escape().
_POS = (r"(?:(?:personal|possessive|reflexive|relative|demonstrative|interrogative|indefinite|"
        r"auxiliary|modal|masculine|feminine|neuter|plural|transitive|intransitive|phrasal) )?"
        r"(?:noun|pronoun|verb|adjective|adverb|determiner|preposition|conjunction|"
        r"interjection|exclamation|particle|prefix|suffix|numeral|article|auxiliary|"
        r"past participle|past tense|measure word)")
_MARKS = re.compile(
    r"(?P<example>[▸‣])|(?P<circled>(?<![一-鿿])[①-⑳❶-❿])|"
    r"(?P<section>(?<!\S)(?:[A-ZÀ-ÖØ-Þ]{4,}|[A-ZÀ-ÖØ-Þ]{2,} [A-ZÀ-ÖØ-Þ]{3,})(?=\s)|用法说明)|"
    r"(?P<number>(?<!\S)[1-9][0-9]?\.?)(?=\s|〔|【)|"
    r"(?P<letter>(?<!\S)[A-Z]\.?)(?=\s+" + _POS + r"\b)|"
    r"(?P<pos>(?<![\w-])" + _POS + r"(?![\w-])|(?<![一-鿿])(?:拟声|区别|[名动形副介连助叹数量代])(?=\s))|"
    r"(?P<line>\r\n|[\r\n])")
_JAPANESE = re.compile(r"([ぁ-ゖァ-ヺー・]+)\s+【([^】\n]+)】")
_JP_LABEL = re.compile(r"【[^】\n]{1,48}】|〖[^〗\n]{1,48}〗")
_PIPE = re.compile(r"\|[^|\n]{1,96}\|")
_PINYIN = re.compile(r"[a-zA-Züāáǎàēéěèīíǐìōóǒòūúǔùǖǘǚǜ·’'-]+(?=\s|[①-⑳])")
_ACCENT = "color:#3485c6;font-weight:600"
_STYLE = {"word": "font-weight:650;font-size:1.08em",
          "sound": "opacity:.73;font-size:.91em;font-style:italic",
          "pos": _ACCENT+";font-size:.86em", "section": _ACCENT+";font-size:.85em;letter-spacing:.04em",
          "label": _ACCENT, "example": _ACCENT, "number": _ACCENT, "circled": _ACCENT, "letter": _ACCENT}


def _header(text, word):
    """Highlight the displayed word. Never add the query to a different result."""
    spans = []
    word = word.strip()
    if word and text.startswith(word) and (len(text) == len(word) or not text[len(word)].isalnum()):
        spans.append((0, len(word), "word"))
    pipe = _PIPE.search(text, 0, 128)
    if pipe and (not spans or pipe.start() >= len(word)) and pipe.start() <= 48 and not re.search(r"[。▸①-⑳]", text[:pipe.start()]):
        spans.append((pipe.start(), pipe.end(), "sound"))
    elif spans and re.fullmatch("[一-鿿]+", word):
        prefix = re.match(r"\s+(?:[1-9]\d?\s+)?", text[len(word):])
        if prefix:
            sound = _PINYIN.match(text, len(word)+prefix.end())
            if sound and (not sound[0].isascii() or sound[0] in ("de", "le", "ma", "ba", "ne")):
                spans.append((*sound.span(), "sound"))
    return spans


def _marks(text, word):
    """Yield nonoverlapping (start, end, style) spans in source order."""
    jp = _JAPANESE.match(text)
    if jp:
        header = [(*jp.span(1), "sound"), (jp.start(2)-1, jp.end(), "word")]
    else:
        header = _header(text, word)
    end = header[-1][1] if header else 0
    yield from header
    if not jp:
        yield from _body_marks(text, end)
        return
    # In this layout brackets after an example marker often enclose inline notes.
    example = re.search("[▸‣]", text[end:])
    stop = end + example.start() if example else len(text)
    labels = [(m.start(), m.end(), "label") for m in _JP_LABEL.finditer(text, end, stop)]
    # A repeated headword can introduce a second grammatical use.
    section = re.compile(re.escape(jp[2]) + r"\s+(?:代名詞|名詞|動詞|形容詞|副詞)(?=[【〖])")
    labels.extend((m.start(), m.end(), "section") for m in section.finditer(text, end, stop))
    cursor = end
    for a, b, kind in sorted(labels + list(_body_marks(text, end))):
        if a >= cursor:
            yield a, b, kind
            cursor = b


def _body_marks(text, end):
    marks = list(_MARKS.finditer(text, end))
    # Only treat standalone digits as dividers when they form a sequence.
    numbers = [m for m in marks if m.lastgroup == "number"]
    sequence = set()
    for a, b in zip(numbers, numbers[1:]):
        first = int(a[0].rstrip("."))
        if (first == 1 or a.start() in sequence) and int(b[0].rstrip(".")) == first+1:
            sequence.update((a.start(), b.start()))
    for m in marks:
        kind = m.lastgroup
        if kind == "number" and m.start() not in sequence:
            continue
        if kind == "pos" and m.start() > end + 60 and not re.search(
                r"(?:[①-⑳]|\b[A-Z]|\b\d{1,2})\.?\s*$", text[m.start()-7:m.start()]):
            continue
        yield (*m.span(), kind)


def _split(text, marks, compact):
    """Pick a single fold point. Returning len(text) keeps the whole answer visible."""
    if compact:
        # One fold keeps later senses accessible even if an example runs into them.
        content = 0
        for start, end, kind in marks:
            if start > 240:
                break
            if kind in ("word", "sound", "pos"):
                content = end
            if kind == "example" and any(ch.isalpha() for ch in text[content:start]):
                return start
    if len(text) <= (320 if compact else 560):
        return len(text)
    boundaries = [a for a, _, kind in marks if kind not in ("word", "sound", "pos") and a > 0]
    size = 240 if compact else 420
    limit = min(size, boundaries[8]) if len(boundaries) > 8 else size
    minimum = 70 if compact else 100
    choices = [a for a in boundaries if minimum <= a <= limit]
    if choices:
        return choices[-1]
    for pattern in (r"[。！？；;]|[.!?](?=\s)", r"\s"):
        ends = [m.end() for m in re.finditer(pattern, text[:size]) if m.end() >= (100 if compact else 160)]
        if ends:
            return ends[-1]
    # No safe boundary, e.g. an unbroken string.
    return len(text)


def _body(text, marks, start, stop):
    """Style marked spans and copy the gaps verbatim, escaping both as HTML."""
    lines = []
    chunks = []
    cursor = start
    mode = "main"

    def flush():
        if not chunks:
            return
        style = {"example": "padding-inline-start:1em;font-size:.9em;opacity:.82;margin:.14em 0",
                 "main": "margin:.28em 0", "section": "margin:.75em 0 .2em"}[mode]
        lines.append(f'<div style="{style}">{"".join(chunks)}</div>')
        chunks.clear()

    for left, right, kind in marks:
        if left < start or right > stop:
            continue
        if cursor < left:
            chunks.append(escape(text[cursor:left]))
        if kind not in ("pos", "word", "sound"):
            flush()
            mode = kind if kind in ("example", "section") else "main"
        token = escape(text[left:right])
        if kind in _STYLE:
            token = f'<span style="{_STYLE[kind]}">{token}</span>'
        chunks.append(token)
        cursor = right
    if cursor < stop:
        chunks.append(escape(text[cursor:stop]))
    flush()
    return "".join(lines)


def formatted_entry(word, text, *, compact=False):
    if not text or not text.strip():
        return ""
    marks = list(_marks(text, word))
    cut = _split(text, marks, compact)
    main = _body(text, marks, 0, cut)
    if cut < len(text):
        main += ('<details><summary style="cursor:pointer;color:#3485c6;font-size:.88em;'
                 'margin:.6em 0">Show more</summary>' + _body(text, marks, cut, len(text)) + '</details>')
    return ('<div class="mmdl-entry" dir="auto" style="text-align:start;line-height:1.48;'
            'white-space:pre-wrap;overflow-wrap:anywhere">' + main + '</div>')
