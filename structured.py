"""Field-level extraction from local dictionary XML. No Anki or filesystem dependencies."""
from dataclasses import dataclass, field
from html import escape
from unicodedata import normalize

PARTS = {
    "headword": "Headword", "pronunciation": "Pronunciation", "pos": "Part of speech",
    "definitions": "Definitions / translations", "examples": "Examples",
    "example_translation": "Example translations",
    "definition_reading": "Translation readings", "example_reading": "Example readings",
    "english_gloss": "English glosses",
    "synonyms": "Synonyms", "inflections": "Inflections", "variants": "Variants",
    "references": "References", "usage_notes": "Notes", "origin": "Origin",
    "labels": "Labels / context", "phrases": "Phrases / subentries", "ipa": "IPA",
    "other": "Other text",
}
FIELDS = {
    "tgr": "labels", "cnt": "labels", "co": "labels", "gg_frg": "labels",
    "hw": "headword", "hv": "variants", "vg": "variants", "pos": "pos", "ps": "pos",
    "inf": "inflections", "xrg": "references", "etym": "origin", "note": "usage_notes",
    "box": "usage_notes", "reg": "labels", "lev": "labels", "ind": "labels", "fld": "labels",
    "gl": "labels", "sj": "labels", "ge": "labels", "gr": "labels", "lg": "labels",
}
SENSES = {"se1", "se2", "msDict", "msThes", "gramb", "semb"}
EXAMPLES = {"eg", "exg"}
SUBENTRIES = {"subEntry", "idmb", "pvsec", "pvg", "idmsec"}
READ_MARKERS = {"ty_pinyin", "ty_jyutping"}
READINGS = {"definition_reading", "example_reading"}
HIDDEN = ("true", "1", "hidden")


@dataclass
class Fragment:
    part: str
    scope: tuple
    example: int
    text: str = ""
    incomplete: bool = False
    separators: list = field(default_factory=list)
    translation: int = 0  # Zero means there is no translation to attach a reading to.

    def finish(self):
        # Strip only explicit separator spans at the outer edges. Internal
        # punctuation and any punctuation typed as part of a word are data.
        start, end = 0, len(self.text)
        for left, right in self.separators:
            if not self.text[start:left].strip():
                start = right
        for left, right in reversed(self.separators):
            if not self.text[right:end].strip():
                end = left
        self.text = self.text[start:end]


@dataclass
class Article:
    fragments: list = field(default_factory=list)
    issues: set = field(default_factory=set)
    groups: dict = field(default_factory=dict)
    # Includes every character, even if suppressed from the displayed fields.
    ledger: list = field(default_factory=list)

    def values(self, part):
        selected = READINGS if part == "reading" else {part}
        return [f.text.strip() for f in self.fragments
                if f.part in selected and not f.incomplete and f.text.strip()]

    def visible(self):
        return "".join(text for key, text in self.ledger if key not in ("hidden", "alternate_ipa"))


def extract(root, bundle=""):
    """Walk an article in reading order, recording both text and its field.

    The owner collects nested text until its element ends. Scope identifies
    the enclosing senses. Example and translation IDs keep adjacent pairs
    distinct even if the user chooses to hide one of their fields.
    """
    article = Article()
    serial = 0

    def visit(node, *, scope=(), example=0, owner=None, header=False,
              sub=False, hidden=False, parent="", translation=0):
        nonlocal serial
        tokens = node.get("class", "").split()
        role = tokens[0] if tokens else ""
        if node.get("hidden") in HIDDEN:
            hidden = True
        if not hidden and node.tag.rsplit("}", 1)[-1] == "img":
            article.issues.add("image")
            if owner:
                owner.incomplete = True
        alternate_ipa = ("t_IPA" in tokens and bundle in
                         ("com.apple.dictionary.NOAD", "com.apple.dictionary.ODE"))
        if not hidden and alternate_ipa:
            owner = Fragment("ipa", scope, example)
            article.fragments.append(owner)
        if (not hidden and owner and owner.part == "headword" and
                role == "gp" and "ty_hom" in tokens):
            owner = Fragment("other", scope, example)
            article.fragments.append(owner)
        if (not hidden and role == "gl" and owner and owner.part in READINGS
                and bundle == "com.apple.dictionary.zhs-ja.Crown"):
            owner = Fragment("labels", scope, example)
            article.fragments.append(owner)
        if not hidden and owner is None:
            if role in SENSES or role in SUBENTRIES or role in EXAMPLES:
                serial += 1
                if role in EXAMPLES:
                    example = serial
                else:
                    scope += (serial,)
                    article.groups[scope] = role
                if role in SUBENTRIES:
                    sub = True
            if role in ("hg", "hwg"):
                header = True
            elif role in ("infg", "hvg", "frmg", "alt-hg"):
                header = False
            part = FIELDS.get(role)
            if role in ("subEntryBlock", "idmb", "pvsec", "cb", "drvb"):
                part = "phrases"
            elif role == "frmg" and parent == "trgg":
                # Usage patterns within translation groups can be whole phrases.
                part = "labels"
            elif role == "frm" and parent == "frmg":
                part = "inflections"
            elif role == "f" and parent == "fg" and bundle == "com.apple.dictionary.ja.Daijirin":
                part = "variants"
            elif role == "sy" and "plural" == (node.text or "").strip():
                part = "labels"
            elif role == "ph" and header:
                part = "pronunciation"
            elif role == "df":
                part = "references" if "t_SeeBelow" in tokens else "definitions"
            elif role == "trans":
                if READ_MARKERS.intersection(tokens):
                    part = "example_reading" if example else "definition_reading"
                elif example or "ty_用例訳" in tokens:
                    part = "example_translation"
                else:
                    part = "definitions"
            elif role in ("ex", "con") and (example or role == "ex"):
                part = "examples"
            elif role == "syn":
                part = "synonyms"
            elif role in ("l", "pv", "idm"):
                part = "other"
            if role == "hw" and sub:
                part = "other"
            if part:
                owner = Fragment(part, scope, example, translation=translation)
                article.fragments.append(owner)

        def add(text):
            if not text:
                return
            if hidden:
                key = "hidden"
            elif owner:
                if role in ("gp", "lbl") and text.strip() in (",", ";", "|", "｜", "▸"):
                    owner.separators.append((len(owner.text), len(owner.text)+len(text)))
                owner.text += text
                key = "alternate_ipa" if owner.part == "ipa" else owner.part
            elif text.strip() and any(c.isalnum() for c in text):
                key = "other"
                article.fragments.append(Fragment(key, scope, example, text))
            else:
                key = "separator"
            article.ledger.append((key, text))

        add(node.text)
        # Only direct sibling translations within this target group can
        # share readings. Each new translation resets the association.
        target = 0
        gloss_group = (role == "trg" and bundle == "com.apple.dictionary.zhs-ja.Crown"
                       and any(n.get("class", "").split()[:1] == ["oup_label"]
                               and n.get("hidden") not in HIDDEN
                               and "".join(n.itertext()).strip() == "English" for n in node))
        for child in node:
            if role == "trg" and not hidden and owner is None:
                classes = child.get("class", "").split()
                if classes[:1] == ["trans"] and not READ_MARKERS.intersection(classes):
                    serial += 1
                    target = serial if child.get("hidden") not in HIDDEN else 0
            child_owner = owner
            if gloss_group and not hidden and owner is None and child.get("hidden") not in HIDDEN:
                child_role = child.get("class", "").partition(" ")[0]
                if child_role in ("trans", "oup_label"):
                    child_owner = Fragment("english_gloss", scope, example)
                    if child_role == "trans":
                        article.fragments.append(child_owner)
            visit(child, scope=scope, example=example, owner=child_owner,
                  header=header, sub=sub, hidden=hidden, parent=role, translation=target)
            # In <df>a<b>b</b>c</df>, ElementTree stores "c" on b.tail.
            # It belongs to df, even if the child was hidden or had a different owner.
            add(child.tail)
        if (not hidden and role == "ph" and "ty_jyutping_sup" in tokens and
                owner and owner.part == "pronunciation" and len(article.fragments) >= 2):
            prior = article.fragments[-2]
            if (prior.part == "pronunciation" and prior.scope == scope and
                    prior.text.strip() == normalize("NFKC", owner.text.strip())):
                article.fragments.pop()

    visit(root)
    for fragment in article.fragments:
        if fragment.separators:
            fragment.finish()
    return article


def render(article, parts):
    """Keep source order and example groups. Never invent a pairing from list positions."""
    if article.issues:
        return ""
    if "reading" in parts:  # Existing connections selected both kinds.
        parts = set(parts) | READINGS
    lines = []
    previous = None
    previous_target = 0
    for f in article.fragments:
        text = f.text.strip()
        if f.incomplete or not text or f.part not in parts:
            continue
        key = (f.scope, f.example)
        value = '<span class="mmdl-' + f.part + '">' + escape(text) + '</span>'
        if f.part in READINGS and f.translation and f.translation == previous_target and key == previous:
            lines[-1] += " " + value
        elif key == previous and f.example and f.part == "example_translation":
            lines[-1] += " — " + value
        else:
            lines.append(value)
        previous = key
        previous_target = f.translation if f.part in ("definitions", "example_translation") or f.part in READINGS else 0
    return "<br>".join(lines)
