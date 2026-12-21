"""Build an installable Anki archive using only the Python standard library."""
import argparse
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parent
RUNTIME_FILES = (
    "__init__.py",
    "editor.py",
    "fill.py",
    "gui.py",
    "connection_dialog.py",
    "widgets.py",
    "lookup.py",
    "profiles.py",
    "packs.py",
    "entry_parser.py",
    "formatter.py",
    "formatted_entry.py",
    "dict_lookup.py",
    "dictionary_metadata.py",
    "dictionary_body.py",
    "dictionary_keys.py",
    "dictionary_sources.py",
    "dictionary_thai.py",
    "dictionary_senses.py",
    "structured.py",
    "structured_lookup.py",
    "convert.py",
    "config.json",
    "config.md",
    "manifest.json",
    "LICENSE",
    "THIRD_PARTY.md",
    "vendor/opencc/__init__.py",
    "vendor/opencc/opencc.py",
    "vendor/opencc/LICENSE.txt",
    "vendor/opencc/NOTICE.txt",
    "vendor/opencc/config/s2t.json",
    "vendor/opencc/config/t2s.json",
    "vendor/opencc/dictionary/STCharacters.txt",
    "vendor/opencc/dictionary/STPhrases.txt",
    "vendor/opencc/dictionary/TSCharacters.txt",
    "vendor/opencc/dictionary/TSPhrases.txt",
)


def build_package(output):
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        for name in RUNTIME_FILES:
            archive.write(ROOT / name, name)
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "dist/mmdl.ankiaddon")
    args = parser.parse_args()
    output = build_package(args.output)
    print(f"Built {output} ({output.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
