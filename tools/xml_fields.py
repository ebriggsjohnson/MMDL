"""Ordered XML field runs and enclosing groups for Oxford audits."""
import re

from tools.body import NS


def modifier(path, text):
    """Classify only observed connectors and modifiers in their enclosing group."""
    word = text.strip(" ,;()\t\n")
    group = path[-2] if len(path) > 1 and path[-1] in ("gp", "underline") else path[-1]
    if group in ("lg", "infg", "frmg", "trgg", "x_xdh"):
        if word in ("or", "and", "&"):
            return "connector"
        if word in ("also", "mainly", "or mainly", "often", "sometimes", "chiefly", "usually"):
            return "qualifier"
    # Plain text directly between inflection tags describes when a form
    # applies. Keep complex restrictions verbatim, including sense references.
    if path[-1] == "infg" or path[-2:] == ("infg", "italic"):
        return "inflection_label" if word == "plural" else "inflection_note"
    return None


def collect(root, groups_to_track, classify):
    """Return ordered fields with the group path owning each occurrence."""
    spans, groups, issues = [], [], set()
    fields = []
    serial = 0

    def visit(node, path=(), scope=(), owner=None, occurrence=None):
        nonlocal serial
        tokens = node.get("class", "").split()
        role = tokens[0] if tokens else node.tag.removeprefix(NS)
        path += (role,)
        if node.get("hidden") in ("true", "1", "hidden"):
            owner = "hidden"
            occurrence = None
        if owner != "hidden" and node.tag.rsplit("}", 1)[-1] == "img":
            issues.add("image")
        # A variant may have its own alternate reading. Keep IPA out of
        # displayed text even inside another field, preserving the parent tail.
        if owner not in (None, "hidden", "ipa") and role == "ph" and "t_IPA" in tokens:
            owner = None
        if owner is None:
            if role in groups_to_track:
                serial += 1
                scope += (serial,)
                groups.append(dict(scope=scope, role=role, classes=tokens[1:]))
            owner = classify(node, path, tokens, issues)

            if owner:
                occurrence = dict(field=owner, scope=scope, text="")
                fields.append(occurrence)

        def add(text):
            if not text:
                return
            key = owner
            if key is None:
                if not text.strip():
                    key = "spacing"
                elif re.fullmatch(r"[\s.,:;|()•]+", text):
                    key = "punctuation"
                elif (label := modifier(path, text)):
                    key = label
                    fields.append(dict(field=key, scope=scope, text=text))
                else:
                    key = "unresolved"
                    issues.add("/".join(path))
            spans.append((key, scope, text))
            if occurrence is not None:
                occurrence["text"] += text

        add(node.text)
        for child in node:
            visit(child, path, scope, owner, occurrence)
            add(child.tail)

    visit(root)
    if "".join(text for _, _, text in spans) != "".join(root.itertext()):
        raise ValueError("Incomplete ledger")
    return groups, fields, spans, issues
