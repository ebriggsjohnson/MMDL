"""Inventory macOS dictionary assets without copying dictionary text."""
import json
import plistlib
import struct
import zlib
from datetime import datetime, timezone
from pathlib import Path

from dictionary_metadata import language_name
from tools.body import records


def inspect_body(path):
    item = {"file": str(path.relative_to(next(p for p in path.parents if p.name == "Resources"))),
            "bytes": path.stat().st_size}
    try:
        with path.open("rb") as stream:
            count = sum(1 for _ in records(stream))
        if not count:
            raise ValueError("No readable records")
        item["records"] = count
    except (ValueError, OSError, struct.error, zlib.error) as exc:
        item["error"] = str(exc)
    return item


def inventory(bundle):
    contents = bundle / "Contents"
    with (contents / "Info.plist").open("rb") as file:
        info = plistlib.load(file)
    codes = [info.get("DCSDictionaryPrimaryLanguage")]
    for pair in info.get("DCSDictionaryLanguages", []):
        codes.extend(pair.get(k) for k in ("DCSDictionaryIndexLanguage", "DCSDictionaryDescriptionLanguage"))
    bodies = [inspect_body(p) for p in sorted((contents / "Resources").rglob("Body.data"))]
    if not any(codes):
        codes.extend(Path(b["file"]).parent.stem for b in bodies)
    return dict(bundle=bundle.name, id=info.get("CFBundleIdentifier"),
                name=info.get("CFBundleDisplayName", bundle.stem),
                version=info.get("CFBundleShortVersionString", info.get("CFBundleVersion")),
                publisher=info.get("DCSDictionaryPublisher"),
                copyright=info.get("DCSDictionaryCopyright"),
                languages=list(dict.fromkeys(language_name(c) for c in codes if c)),
                allocated_bytes=sum(p.stat().st_blocks * 512 for p in contents.rglob("*") if p.is_file()),
                bodies=bodies)


def main():
    root = Path("/System/Library/AssetsV2")
    items = [inventory(p) for p in sorted(root.glob("*DictionaryServices*/*/AssetData/*.dictionary"))]
    bodies = [body for item in items for body in item["bodies"]]
    summary = dict(bundles=len(items), databases=len(bodies),
                   unreadable=sum("error" in body for body in bodies),
                   empty_bundles=sum(not item["bodies"] for item in items),
                   records=sum(body.get("records", 0) for body in bodies))
    report = dict(captured=datetime.now(timezone.utc).isoformat(), summary=summary, dictionaries=items)
    path = Path("datasets/inventory.json")
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8")
    print(summary)
    for item in items:
        if not item["bodies"] or any("error" in b for b in item["bodies"]):
            print(item["bundle"], [b.get("error") for b in item["bodies"]][:2])


if __name__ == "__main__":
    main()
