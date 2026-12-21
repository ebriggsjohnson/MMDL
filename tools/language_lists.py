"""Extend the offline frequency sample without changing the original regression set."""
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
import tarfile
from zipfile import ZipFile
from hashlib import sha256
import json
from urllib.error import HTTPError
from urllib.request import urlopen

from tools.frequency_lists import OUT, ROOT

FOLDER = OUT / "languages"
CODES = "ar bg bn ca cs da de el en es fi fr he hi hr hu id it ja kk ko ml ms nl no pl pt ro ru sk sv ta te th tr uk ur vi zh_cn zh_tw".split()


def download(code):
    dest = FOLDER / (code + ".txt")
    for size in ("50k", "full"):
        url = ROOT + f"hermitdave/FrequencyWords/master/content/2018/{code}/{code}_{size}.txt"
        try:
            if (OUT / dest.name).exists():
                source = json.loads((OUT / "sources.json").read_text())[code]
                url = source["url"]
                data = (OUT / dest.name).read_bytes()
            else:
                data = urlopen(url, timeout=25).read()
            rows = data.decode("utf-8-sig").splitlines()
            if not rows or not rows[0].split()[-1].isdigit():
                raise ValueError(code)
            dest.write_bytes(data)
            return code, dict(url=url, sha256=sha256(data).hexdigest(), rows=len(rows))
        except HTTPError as error:
            if error.code != 404:
                raise
    return code, None


LEIPZIG = dict(zip("as gu kn mr ne or pa sa".split(), "asm guj kan mar nep ori pan san".split()))


def corpus(code):
    counts = Counter()
    if code == "yue":
        path = FOLDER / "yue.zip"
        files = json.load(urlopen("https://pypi.org/pypi/pycantonese/3.4.0/json", timeout=20))["urls"]
        wheel = next(x for x in files if x["filename"].endswith(".whl"))
        url = wheel["url"]
        if not path.exists():
            path.write_bytes(urlopen(url, timeout=30).read())
        if sha256(path.read_bytes()).hexdigest() != wheel["digests"]["sha256"]:
            raise ValueError("Unexpected PyCantonese archive")
        with ZipFile(path) as z:
            for name in sorted(z.namelist()):
                if name.startswith("pycantonese/data/hkcancor/") and name.endswith(".cha"):
                    for line in z.read(name).decode().splitlines():
                        if line.startswith("*") and ":" in line:
                            counts.update(w for w in line.partition(":")[2].split()
                                          if all("一" <= c <= "鿿" for c in w))
    else:
        key = LEIPZIG[code]
        base = key + "_wikipedia_2021_10K"
        url = "https://downloads.wortschatz-leipzig.de/corpora/" + base + ".tar.gz"
        path = FOLDER / (key + ".tar.gz")
        if not path.exists():
            path.write_bytes(urlopen(url, timeout=30).read())
        with tarfile.open(path) as archive:
            for line in archive.extractfile(base + "/" + base + "-words.txt"):
                _, word, number = line.decode().rstrip("\n").split("\t")
                if word and not any(c.isspace() for c in word):
                    counts[word] += int(number)
    data = "".join(f"{w} {n}\n" for w, n in counts.most_common()).encode()
    (FOLDER / (code + ".txt")).write_bytes(data)
    return dict(url=url, sha256=sha256(data).hexdigest(), rows=len(counts))


if __name__ == "__main__":
    FOLDER.mkdir(exist_ok=True, parents=True)
    with ThreadPoolExecutor(4) as pool:
        results = dict(pool.map(download, CODES))
    for code in [*LEIPZIG, "yue"]:
        results[code] = corpus(code)
    (FOLDER / "sources.json").write_text(json.dumps(results, indent=2))
    print(len(results), {k:v and v["rows"] for k,v in results.items() if not v or v["rows"] < 10000})
