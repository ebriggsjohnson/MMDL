"""Download public plain-text frequency data to the ignored development directory."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
from urllib.request import urlopen

OUT = Path("datasets/frequency")
ROOT = "https://raw.githubusercontent.com/"
SOURCES = {lang: ROOT + f"hermitdave/FrequencyWords/master/content/2018/{lang}/{lang}_50k.txt"
           for lang in ("en", "zh_cn", "ja", "fr", "es", "de", "ko", "ru")}
SOURCES["ja"] = SOURCES["ja"].replace("50k", "full")
SOURCES["google_en"] = ROOT + "first20hours/google-10000-english/master/google-10000-english.txt"


def fetch(item):
    lang, url = item
    path = OUT / (lang + ".txt")
    try:
        data = path.read_bytes() if path.exists() else urlopen(url, timeout=30).read()
        rows = data.decode("utf-8-sig").splitlines()
        if len(rows) < 10000 or (lang != "google_en" and not rows[0].split()[-1].isdigit()):
            raise ValueError("Unexpected frequency list")
        path.write_bytes(data)
        print(lang, len(rows), flush=True)
        return lang, dict(url=url, sha256=hashlib.sha256(data).hexdigest(), size=len(rows))
    except (OSError, ValueError) as exc:
        print(lang, exc, flush=True)
        return lang, None


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True, parents=True)
    with ThreadPoolExecutor(4) as pool:
        sources = dict(pool.map(fetch, SOURCES.items()))
    (OUT / "sources.json").write_text(json.dumps(sources, indent=2))
    if not all(sources.values()):
        raise SystemExit(1)
