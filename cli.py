#!/usr/bin/env python3
"""Standalone macOS lookup and CSV export.

Examples:
    python3 cli.py --list-dicts
    python3 cli.py --dict 现代汉语规范词典 学习
    python3 cli.py --dict "New Oxford American Dictionary" --parts definitions apple
    python3 cli.py --file words.txt --output definitions.csv

The preset is chosen by dictionary name unless --profile is supplied.
"""

import argparse
import csv
import sys
from contextlib import nullcontext

from lookup import lookup_macos
from profiles import BUILTIN_PROFILES, available_profiles, default_profile_id_for_dict


def main():
    parser = argparse.ArgumentParser(
        description="Look up words in macOS dictionaries"
    )
    parser.add_argument("words", nargs="*", help="Words to look up")
    parser.add_argument("--file", "-f", help="Read words from file (one per line)")
    parser.add_argument("--stdin", action="store_true", help="Read words from stdin")
    parser.add_argument("--output", "-o", help="Write CSV to file (default: stdout)")
    parser.add_argument(
        "--parts", "-p", default="pos,definitions,examples",
        help="Comma-separated parts to include: pinyin,pronunciation,pos,definitions,examples,usage_notes,variants,register,cross_reference"
    )
    parser.add_argument("--raw", action="store_true", help="Print raw text (macOS only)")
    parser.add_argument("--list-dicts", action="store_true", help="List available dictionaries")
    parser.add_argument("--dict", "-d", help="Select specific macOS dictionary by partial name")
    parser.add_argument(
        "--profile", default=None,
        help="Optional parsing preset ID; otherwise chosen by dictionary name."
    )

    args = parser.parse_args()
    parts = set(args.parts.split(","))

    profile_id = args.profile or default_profile_id_for_dict(args.dict)
    profile = BUILTIN_PROFILES.get(profile_id)
    if profile is None:
        print(f"Unknown profile '{args.profile}'. Available: "
              f"{', '.join(sorted(BUILTIN_PROFILES))}", file=sys.stderr)
        sys.exit(1)

    # --- List dicts mode ---
    if args.list_dicts:
        _list_dicts()
        return

    if profile_id == "noad_respelling":
        if profile_id not in available_profiles(args.dict):
            parser.error("Select New Oxford American Dictionary for this pronunciation preset.")
        parts = {"pronunciation"}

    # --- Gather words ---
    words = list(args.words) if args.words else []
    if args.file:
        with open(args.file, "r", encoding="utf-8") as f:
            for line in f:
                w = line.strip()
                if w and not w.startswith("#"):
                    words.append(w)
    if args.stdin:
        for line in sys.stdin:
            w = line.strip()
            if w:
                words.append(w)

    if not words:
        parser.print_help()
        sys.exit(1)

    from dict_lookup import MacOSDictionary
    backend = MacOSDictionary()
    if args.raw:
        backend.select_dictionary(args.dict or None, partial=True)
        for word in words:
            print(f"=== {word} ===")
            print(backend.lookup(word) or "[Not found]")
            print()
        return

    # Close an output file on errors too, but leave the caller's stdout open.
    output = (open(args.output, "w", encoding="utf-8-sig", newline="")
              if args.output else nullcontext(sys.stdout))
    with output as stream:
        writer = csv.writer(stream)
        writer.writerow(["Word", "macOS Definition"])
        for word in words:
            answer = lookup_macos(word, backend, parts, args.dict, profile, partial=True)
            writer.writerow([word, answer])
    if args.output:
        print(f"Wrote {len(words)} entries to {args.output}", file=sys.stderr)


def _list_dicts():
    from packs import pack_for_dictionary
    try:
        from dict_lookup import MacOSDictionary
        d = MacOSDictionary()
        dicts = d.list_dictionaries()
        if dicts:
            print("macOS Dictionaries:")
            for name, short in sorted(dicts):
                curated = bool(pack_for_dictionary(name)["dictionary_names"])
                print(f"  {name} ({short})" + (" [curated]" if curated else ""))
        else:
            print("No downloaded dictionaries found, or macOS dictionary discovery is unavailable.")
    except Exception as e:
        print(f"macOS: unavailable ({e})")



if __name__ == "__main__":
    main()
