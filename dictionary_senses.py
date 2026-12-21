"""Resolve local Oxford sense pointers without evaluating XPath."""
import re

if __package__:
    from .dictionary_sources import route
    from .structured import HIDDEN
else:
    from dictionary_sources import route
    from structured import HIDDEN


_ROUTES = {
    "com.apple.dictionary.ta-en.oup": "ta-en",
    "com.apple.dictionary.te-en.oup": "te-en",
    "com.apple.dictionary.ur-en.oup": "ur-en",
}
_POINTER = re.compile(
    r"xpointer\(//\*\[@id='([tu]_id[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})'\]\)"
)


def linked_sense(root, fragment, bundle, direction):
    """Return the single visible encl identified within a verified target article."""
    if (bundle not in _ROUTES or direction != _ROUTES[bundle]
            or route(bundle, root.get("id", "")) != direction):
        return None
    match = _POINTER.fullmatch(fragment)
    if not match or match[1][0] != direction[0]:
        return None
    found = None
    pending = [root]
    while pending:
        node = pending.pop()
        if node.get("hidden") in HIDDEN:
            continue
        if node.get("id") == match[1]:
            if found is not None or node.get("class", "").split()[:1] != ["encl"]:
                return None
            found = node
        pending.extend(node)
    return found
