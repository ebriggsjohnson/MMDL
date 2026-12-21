"""Build or time an offline prototype in a separate CLI process."""
import argparse
import json
import plistlib
import random
import resource
import statistics
from pathlib import Path
from time import perf_counter

from tools.index import build, session


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", choices=["SDCC", "NOAD"])
    parser.add_argument("--build", action="store_true")
    args = parser.parse_args()
    inventory = json.loads(Path("datasets/inventory.json").read_text())
    item, = [d for d in inventory["dictionaries"] if d["id"].endswith("." + args.source)]
    path, = Path("/System/Library/AssetsV2").glob(
        "*DictionaryServices*/*/AssetData/" + item["bundle"])
    info = plistlib.loads((path / "Contents/Info.plist").read_bytes())
    body = path / "Contents/Resources/Body.data"
    target = Path("datasets/index") / (args.source + ".sqlite")
    params = body, target, info["CFBundleIdentifier"], info["CFBundleShortVersionString"]
    start = perf_counter()
    if args.build:
        build(*params)
        print("build seconds", perf_counter() - start)
    else:
        with session(*params) as index:
            assert index.find("go" if args.source == "NOAD" else "无为")
            print("open + first hit ms", (perf_counter() - start) * 1000)
            for query in ("count(*)", "count(distinct nullif(title,''))", "sum(title='')",
                          "sum(article)"):
                print(query, index.db.execute("SELECT " + query + " FROM records").fetchone()[0])
            print("aliases", index.db.execute("SELECT count(*) FROM aliases").fetchone()[0])
            words = random.Random(42).sample(
                [r[0] for r in index.db.execute("SELECT DISTINCT title FROM records WHERE title!='' ORDER BY title")], 2000)
            times = []
            start = perf_counter()
            for word in words:
                before = perf_counter()
                if not index.find(word):
                    raise ValueError("Missing indexed title")
                times.append((perf_counter() - before) * 1000)
            print("queries/s", len(words) / (perf_counter() - start),
                  "median/p95 ms", statistics.median(times), sorted(times)[1899])
    print("index bytes", target.stat().st_size, "peak RSS bytes",
          resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


if __name__ == "__main__":
    main()
