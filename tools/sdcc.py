"""Audit SDCC text nodes and build conservative structured candidates offline."""
import json
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
from pathlib import Path
from xml.etree import ElementTree as ET

from entry_parser import ParsedEntry, Sense
from tools.body import NS, records
from tools.evaluate import compact

FIELDS = {"hw": "headword", "ph": "pronunciation", "sn": "number",
          "pos": "pos", "reg": "register", "df": "definition", "ex": "examples"}


# Entry-level labels have a different scope from labels within a sense.
SECTIONS = {
    "entry/hg/gg": "grammar",
    "entry/sg/se1/posg/pos": "shared_pos",
    "entry/sg/se1/msDict/vg": "alternate_form",
    "entry/etym": "origin",
    "entry/sg/se1/vg": "alternate_form",
    "entry/hg/vg": "variants",
    "entry/hg/lg/reg": "register",
    "entry/sg/se1/lg/reg": "register",
    "entry/sg/se1/msDict/xrg": "cross_reference",
}


@dataclass
class ReferencedSense(Sense):
    cross_reference: str = ""


@dataclass
class LeadingReference(ReferencedSense):
    reference_first: bool = True


@dataclass
class AnnotatedSense(ReferencedSense):
    origin: str = ""
    alternate_form: str = ""


@dataclass
class NotedSense(ReferencedSense):
    usage_notes: str = ""


@dataclass
class NestedSense(Sense):
    subsenses: list = field(default_factory=list)


@dataclass
class Compound(ParsedEntry):
    headword: str = ""
    pos: str = ""


@dataclass
class CompoundEntry(ParsedEntry):
    subentries: list = field(default_factory=list)


@dataclass
class CompoundSense(Sense):
    subentries: list = field(default_factory=list)


def extract(root, *, compound=False):
    """Keep an ordered ledger. A child's tail belongs to its parent."""
    ledger = []
    senses = []
    issues = set()
    header = defaultdict(list)
    children = []
    child_text = []
    parent_links = []
    # Preserve placement without guessing whether a sibling variant applies
    # to just the preceding sense or several senses.
    between = set()
    for group in root.iter():
        if "se1" in group.get("class", "").split():
            later = False
            for node in reversed(list(group)):
                if node.get("hidden") in ("true", "hidden", "1"):
                    continue
                if "se2" in node.get("class", "").split():
                    later = True
                elif later and "vg" in node.get("class", "").split():
                    between.add(node)


    def visit(node, path=(), owner=None, hidden=False, sense=None):
        classes = node.get("class", "").split()
        role = classes[0] if classes else node.tag
        if node is root and node.tag == NS + "entry":
            role = "entry"
        path += (role,)
        hidden = hidden or node.get("hidden") in ("true", "hidden", "1")
        if not hidden:
            if path in (("entry", "subEntryBlock", "subEntry"),
                        ("entry", "sg", "se1", "se2", "subEntryBlock", "subEntry")):
                spans, problems, entry = extract(node, compound=True)
                ledger.extend(spans)
                issues.update("compound: " + problem for problem in problems)
                # Each child checks its own field order before link ownership is resolved.
                visible_child = "".join(text for key, text in spans if key != "hidden")
                if sense is None:
                    children.append(entry)
                    child_text.append(visible_child)
                else:
                    sense["children"].append(entry)
                    sense["child_text"].append(visible_child)
                if "cross_reference" in entry.sections:
                    links = [a for group in node for ref in group
                             if "xrg" in ref.get("class", "").split() for a in ref.iter("a")]
                    if links and all(a.get("type") == "seealso" and
                                     a.get("title") == root.get(NS + "title") for a in links):
                        parent_links.append(entry.sections.pop("cross_reference"))
                return
            if role == "se2" or (compound and path == ("subEntry", "msDict") and
                                 any("df" in c.get("class", "").split() for c in node)):
                if sense is not None:
                    issues.add("nested sense")
                sense = defaultdict(list)
                senses.append(sense)
            if node.tag.rsplit("}", 1)[-1] == "img":
                issues.add("image")
            if (role == "msDict" and sense is not None and "t_subsense" in classes
                    and path[-2] == "se2"):
                sub = defaultdict(list)
                sense["subsenses"].append(sub)
                sense = sub
            if (role == "msDict" and sense is not None and (node.text or "").strip() == "见下"
                    and any("t_SeeBelow" in c.get("class", "").split() for c in node)):
                parts = []
                sense["cross_reference"].append(parts)
                owner = "cross_reference", parts
            if role == "note" and owner is None and not (
                    "t_Oxford_copyright" in classes or "t_gloss" in classes):
                parts = []
                (header if sense is None else sense)["note"].append(parts)
                owner = "note", parts
                if not len(node) or "lbl" not in node[0].get("class", "").split() or (
                    "".join(node[0].itertext()).strip() != "用法说明"
                ):
                    issues.add("unknown note label")
            section = SECTIONS.get("/".join(path))
            if section == "alternate_form" and node in between and senses:
                section = "alternate_after_" + str(len(senses))
            if section == "cross_reference" and "cross_reference" in header and "note" in header:
                section = "additional_reference"
            if role == "note" and sense is None:
                if "t_Oxford_copyright" in classes:
                    section = "copyright"
                elif "t_gloss" in classes:
                    section = "gloss"
            if compound:
                section = {
                    "subEntry/x_xoh/etym": "origin",
                    "subEntry/x_xoh/l": "headword",
                    "subEntry/x_xoh/posg/pos": "pos",
                    "subEntry/x_xoh/lg/reg": "register",
                    "subEntry/msDict/xrg": "cross_reference",
                }.get("/".join(path))
            if path == ("entry", "hg", "hw", "gp") and "ty_hom" in classes:
                parts = []
                header["homograph"].append(parts)
                owner = "homograph", parts
            elif path[:-1] in (("entry", "sg", "se1", "se2", "msDict"),
                              ("subEntry", "se2", "msDict")) and role in ("xrg", "vg", "etym"):
                name = {"xrg": "cross_reference", "vg": "alternate_form", "etym": "origin"}[role]
                parts = []
                sense[name].append(parts)
                owner = name, parts
            elif section and owner is None:
                parts = []
                header[section].append(parts)
                owner = section, parts
            elif role == "df" and "t_SeeBelow" in classes and owner and owner[0] == "cross_reference":
                pass  # The linked headwords belong to the preceding 见下 marker.
            elif role in FIELDS:
                name = FIELDS[role]
                dest = header if name in ("headword", "pronunciation") else sense
                if dest is None or owner is not None:
                    issues.add("unexpected field nesting")
                    owner = None
                else:
                    parts = []
                    dest[name].append(parts)
                    owner = name, parts

        def add(text):
            if not text:
                return
            if hidden:
                field = "hidden"
            elif owner is not None:
                field, parts = owner
                parts.append(text)
            elif not text.strip():
                field = "spacing"
            else:
                field = "unresolved"
                issues.add("/".join(path))
            ledger.append((field, text))

        add(node.text)
        for child in node:
            visit(child, path, owner, hidden, sense)
            add(child.tail)

    visit(root)

    def one(group, name, required=False):
        items = group.get(name, [])
        if len(items) > 1:
            issues.add("multiple " + name)
        value = "".join(items[0]).strip() if items else ""
        if required and not value:
            issues.add("missing " + name)
        return value

    headword = one(header, "headword", True)
    printed = (not compound and headword != root.get(NS + "title") and
               "·" in headword and headword.replace("·", "") == root.get(NS + "title"))
    if not compound and not printed and headword != root.get(NS + "title"):
        issues.add("headword mismatch")
    latin = headword.isascii() and any(c.isalpha() for c in headword)
    pronunciation = one(header, "pronunciation", (not latin and not compound) or "pronunciation" in header)
    if compound:
        result = Compound(pronunciation=pronunciation, headword=headword, pos=one(header, "pos"))
    elif children:
        result = CompoundEntry(pronunciation=pronunciation, subentries=children)
    else:
        result = ParsedEntry(pronunciation=pronunciation)
    if printed:
        result.sections["printed_headword"] = headword
    if "homograph" in header:
        number = one(header, "homograph", True)
        markers = [node.get("homograph") for node in root.iter()
                   if "hw" in node.get("class", "").split()]
        if not number.isdecimal() or markers != [number]:
            issues.add("invalid homograph")
        result.sections["homograph"] = number
    for key in header:
        if key == "variants":
            variants = ["".join(parts).strip() for parts in header[key]]
            if not all(variants):
                issues.add("empty variant")
            result.sections[key] = "".join(variants)
        elif key in SECTIONS.values() or key.startswith("alternate_after_") or key in ("copyright", "gloss", "additional_reference"):
            result.sections[key] = one(header, key, True)
    def usage(parts):
        label = "".join(parts).strip()
        text = label.removeprefix("用法说明").strip()
        if not text or not label.startswith("用法说明"):
            issues.add("invalid usage note")
        return text

    if "note" in header:
        result.sections["usage_notes"] = "\n".join(usage(parts) for parts in header["note"])
    if not senses and not children and not (compound and result.sections.get("cross_reference")):
        issues.add("missing senses")

    def build_sense(group):
        if "children" in group:
            if set(group) - {"children", "child_text", "number"}:
                issues.add("mixed compound sense")
            return CompoundSense(number=one(group, "number"), subentries=group["children"])
        link = one(group, "cross_reference")
        definitions = group.get("definition", [])
        if len(definitions) > 1 and all("".join(d).strip() for d in definitions):
            definition = one(group, "register") + "".join("".join(d).strip() for d in definitions)
        else:
            definition = one(group, "register") + one(group, "definition", not link and not group.get("subsenses"))
        examples = ["".join(parts).strip().lstrip("|｜ ").rstrip("。")
                    for parts in group.get("examples", [])]
        args = one(group, "number"), one(group, "pos"), definition.rstrip("。"), examples
        if "note" in group:
            if len(group["note"]) != 1 or {"subsenses", "origin", "alternate_form"}.intersection(group):
                issues.add("mixed sense note")
            return NotedSense(*args, link, usage(group["note"][0]))
        if "subsenses" in group:
            if link or "origin" in group or "alternate_form" in group:
                issues.add("mixed subsense")
            return NestedSense(*args, subsenses=[build_sense(sub) for sub in group["subsenses"]])
        if "origin" in group or "alternate_form" in group:
            return AnnotatedSense(*args, link, one(group, "origin"), one(group, "alternate_form"))
        elif link and any(key in group and list(group).index("cross_reference") <
                          list(group).index(key) for key in ("definition", "examples")):
            return LeadingReference(*args, link)
        else:
            return ReferencedSense(*args, link) if link else Sense(*args)

    result.senses = [build_sense(group) for group in senses]
    if "".join(text for _, text in ledger) != "".join(root.itertext()):
        raise ValueError("Incomplete XML ledger")
    if not issues:
        # Check the field order and all retained text, allowing only display punctuation.
        output = headword + result.sections.get("homograph", "")
        output += result.pronunciation
        if compound:
            output += result.pos
        output += result.sections.get("variants", "") + result.sections.get("register", "")
        output += result.sections.get("grammar", "") + result.sections.get("shared_pos", "")
        output += result.sections.get("origin", "")
        for index, (sense, group) in enumerate(zip(result.senses, senses), 1):
            output += sense.number + sense.pos
            origin = getattr(sense, "origin", "")
            trailing_origin = (origin and "definition" in group and
                               list(group).index("definition") < list(group).index("origin"))
            if not trailing_origin:
                output += origin
            if isinstance(sense, LeadingReference):
                output += sense.cross_reference
            output += sense.definition + "".join(sense.examples)
            if trailing_origin:
                output += origin
            output += getattr(sense, "alternate_form", "")
            if not isinstance(sense, LeadingReference):
                output += getattr(sense, "cross_reference", "")
            for sub in getattr(sense, "subsenses", []):
                output += sub.number + sub.pos + sub.definition + "".join(sub.examples)
            if isinstance(sense, NotedSense):
                output += "用法说明" + sense.usage_notes
            output += "".join(group.get("child_text", []))
            output += result.sections.get("alternate_after_" + str(index), "")
        # SDCC places some reading links after the usage note.
        for key in header:
            if key in ("cross_reference", "alternate_form", "copyright", "gloss", "additional_reference"):
                output += result.sections[key]
            elif key == "note":
                output += "".join("用法说明" + t for t in result.sections["usage_notes"].split("\n"))
        output += "".join(child_text)
        visible = "".join(text for field, text in ledger if field != "hidden")
        punctuation = str.maketrans("", "", "。|｜")
        if compact(output).translate(punctuation) != compact(visible).translate(punctuation):
            issues.add("field reconstruction mismatch")
    if parent_links:
        if len(parent_links) != 1 or "cross_reference" in result.sections:
            issues.add("multiple parent links")
        else:
            result.sections["cross_reference"] = parent_links[0]
    return ledger, sorted(issues), result


def candidate(root, raw):
    ledger, issues, result = extract(root)
    visible = "".join(text for field, text in ledger if field != "hidden")
    if not raw or compact(raw) != compact(visible):
        issues.append("lookup mismatch")
    return None if issues else result, issues


def select_candidate(roots, raw):
    """Require a unique visible match, even when another layout is unsupported."""
    if not raw:
        return None, "miss"
    matches = []
    for root in roots:
        entry, issues = candidate(root, raw)
        if "lookup mismatch" not in issues:
            matches.append(entry)
    if not matches:
        return None, "unaligned"
    if len(matches) > 1:
        return None, "ambiguous"
    return matches[0], "candidate" if matches[0] else "unsupported"


def main():
    folder = Path("datasets/step5")
    folder.mkdir(exist_ok=True, parents=True)
    inventory = json.loads(Path("datasets/inventory.json").read_text())
    item, = [d for d in inventory["dictionaries"] if d["id"] == "com.apple.dictionary.zh_CN.SDCC"]
    body, = Path("/System/Library/AssetsV2").glob(
        "*DictionaryServices*/*/AssetData/" + item["bundle"] + "/Contents/Resources/Body.data")
    totals, fields, issues = Counter(), Counter(), Counter()
    examples = defaultdict(list)
    with body.open("rb") as stream, (folder / "sdcc.jsonl.tmp").open("w") as out:
        for n, xml in enumerate(records(stream), 1):
            root = ET.fromstring(xml)
            ledger, problems, result = extract(root)
            totals["records"] += 1
            totals["fallback" if problems else "candidate"] += 1
            fields.update(key for key, _ in ledger)
            issues.update(problems)
            for problem in problems:
                if len(examples[problem]) < 5:
                    examples[problem].append(n)
            row = dict(n=n, id=root.get("id"), issues=problems, spans=ledger,
                       entry=None if problems else asdict(result))
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
    if totals["records"] != item["bodies"][0]["records"]:
        raise ValueError("Refresh inventory")
    (folder / "sdcc.jsonl.tmp").replace(folder / "sdcc.jsonl")
    summary = dict(totals=totals, spans=fields, issues=dict(issues.most_common()), examples=examples)
    (folder / "sdcc.json").write_text(json.dumps(summary, indent=2))
    print(totals, fields, issues.most_common(12))


if __name__ == "__main__":
    main()
