"""Compare user-entered forms with live local DictionaryServices entries."""
from collections import Counter
from html import escape
import json
from pathlib import Path

from tools.frequency_lists import OUT

GROUPS = {
    "ko": ["먹다 먹어 먹어요 먹었다 먹었습니다 먹는", "가다 가요 갔다 갑니다", "사람 사람이 사람을 사람들", "나 내가 나는", "좋다 좋은 좋아요"],
    "el": ["γράφω γράφεις γράφουμε έγραψα", "άνθρωπος ανθρώπου άνθρωποι ανθρώπων", "είμαι είναι ήταν"],
    "ta": ["மரம் மரங்கள் மரத்தை மரத்தில்", "படி படிக்கிறேன் படித்தேன்"],
    "bn": ["বই বইটি বইগুলো বইয়ের", "করা করি করেছিলাম"],
    "sa": ["राम रामः रामम् रामस्य रामेण", "भू भवति भवन्ति"],
    "yue": ["食 食咗 食緊", "有 冇 有冇"],
    "th": ["กิน กินแล้ว กำลังกิน", "ฉัน ขอโทษ ฉันขอโทษ"],
    "ja": ["食べる 食べます 食べた 食べて 食べない", "行く 行った 行きます", "高い 高かった 高くない"],
    "es": ["hablar hablo hablas hablamos hablé hablaron hablando hablado", "ir voy fui fueron ido", "ser soy fui fueron", "casa casas"],
    "fr": ["aller vais va allons allé allées", "manger mange mangeons mangé", "cheval chevaux"],
    "de": ["gehen gehe geht ging gegangen", "Haus Hauses Häuser Häusern", "sein bin war gewesen"],
    "ru": ["книга книги книгу книгой книгами", "читать читаю читали читал"],
    "fi": ["talo talot talossa taloissa talostani"],
    "en": ["go goes going went gone", "run runs running ran", "mouse mice", "see saw seen", "good better best"],
    "zh_cn": ["吃 吃了 吃过 吃饭", "人 人们", "学习 学过"],
}
OUTDIR = OUT / "forms"


def classify(base, raw):
    if not raw or not raw.strip():
        return "No result"
    if not base or not base.strip():
        return "Base unavailable"
    return "Same text" if raw == base else "Different text"


def capture():
    from dict_lookup import MacOSDictionary
    db = MacOSDictionary()
    installed = {d["name"]: d for d in db.list_dictionary_details()}
    routes = json.loads((OUT / "languages/run.json").read_text())["frequency"]
    data = []
    for code, groups in GROUPS.items():
        name = routes[code]["name"]
        source = installed[name]
        db.select_dictionary(name)
        for group in groups:
            words = group.split()
            values = [db.lookup(word) for word in words]
            data.append(dict(code=code, dictionary=name, bundle=Path(source["path"]).name,
                             rows=[dict(word=w, raw=v, status=classify(values[0], v))
                                   for w, v in zip(words, values)]))
    OUTDIR.mkdir(exist_ok=True, parents=True)
    (OUTDIR / "results.json").write_text(json.dumps(data, ensure_ascii=False, indent=2))
    print(Counter(r["status"] for g in data for r in g["rows"][1:]))


if __name__ == "__main__":
    capture()


def review():
    from dictionary_metadata import language_name
    data = json.loads((OUTDIR / "results.json").read_text())
    guides = {
        "먹다": "The dictionary form returns a full entry. Even the polite present and past forms were empty.",
        "가다": "If the learner meant ‘go’, 가요 is misleading. The dictionary supplies the noun for a song.",
        "사람": "Adding a subject or object particle, or the plural marker, prevented lookup here.",
        "γράφω": "The dictionary knows the verb but missed the other forms tested.",
        "είμαι": "A learner looking for a form of ‘be’ gets a noun for ‘being’.",
        "மரம்": "Compare the single noun with the plural, object and location forms.",
        "বই": "This noun is recognized on its own. The forms with added endings are not.",
        "राम": "The reference spelling itself returns an adjective. The form with a final visarga returns the name Rama. A shared text does not establish the intended sense.",
        "食": "These are aspect markers in Cantonese. They are a separate issue from conjugation.",
        "有": "Compare the positive, negative and question forms. These are related expressions.",
        "กิน": "This tests Thai phrases with markers, not verb conjugation.",
        "ฉัน": "These Thai words and the phrase are separate queries. Compare the full phrase with its parts.",
        "食べる": "The dictionary returns the same full article across several forms, including the negative. The article does not tell us which ending was entered.",
        "行く": "行った can be read as いった or おこなった. The result here covers ‘do’ rather than the ‘went’ reading.",
        "hablar": "Several forms lead to the verb. For hablas the dictionary returns a noun referring to speech.",
        "ir": "Voy points to ir. Fui can go with either ir or ser, and this dictionary returns ser.",
        "ser": "Soy returns the English food word. Fui and fueron return the entry for ser.",
        "manger": "Even the starting spelling returns English ‘manger’. Mangeons returns the French article.",
        "gehen": "Geht returns the complete article. Ging and gegangen get their own short grammatical notes.",
        "sein": "Bin and war both return English nouns. Look for the direction of the translation.",
        "книга": "Different Russian cases return the same article.",
        "talo": "Several Finnish case forms work. The longer form with a possessive ending misses.",
        "go": "Went shares the entry with go. Goes returns an artist’s name.",
        "see": "Saw gives the cutting tool. Seen gives a grammatical reference to see.",
        "吃": "These examples test particles and compounds in Chinese, not conjugation.",
    }
    page = ["""<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>What did the dictionary return?</title><style>
body{margin:32px auto;padding:0 18px;max-width:1060px;color:#193642;background:#f5f6f0;font:16px/1.55 system-ui}
h1,h2,h3,p{margin:0 0 12px}h2{margin-top:30px}nav{display:flex;flex-wrap:wrap;gap:6px}
a{background:#dcece5;color:#15544b;padding:5px 10px;border-radius:6px;text-decoration:none}
article{background:white;border-radius:14px;padding:20px;margin:14px 0}summary{cursor:pointer}
details{margin:8px 0;border-top:1px solid #dee6e6;padding:10px 0}b{display:inline-block;min-width:126px;font-size:18px}
small{color:#47626c}em{font:600 13px system-ui;background:#e3edf9;border-radius:6px;padding:4px 8px}
.same{background:#d6f0df}.miss{background:#ffe5ce}section{white-space:pre-wrap;overflow-wrap:anywhere;padding:10px 0}
summary div{color:#485957;margin-top:5px}details[open] summary div{display:none}
</style><h1>What did the dictionary return?</h1>
<p>Local macOS lookups through MMDL. Expand any result to read the full returned text. Each group compares the first query with related forms or expressions. Identical text can still correspond to a different sense than you intended.</p><nav>"""]
    page.extend(f'<a href="#{code}">{escape(language_name("zh_CN" if code=="zh_cn" else code))}</a>'
                for code in GROUPS)
    page.append("</nav>")
    previous = None
    for g in data:
        code = g["code"]
        if code != previous:
            lang = language_name("zh_CN" if code == "zh_cn" else code)
            page.append(f'<h2 id="{code}">{escape(lang)}</h2><small>{escape(g["dictionary"])}</small>')
            previous = code
        first = g["rows"][0]["word"]
        page.append("<article><h3>" + " · ".join(escape(r["word"]) for r in g["rows"]) + "</h3>")
        if first in guides:
            page.append("<p>" + escape(guides[first]) + "</p>")
        for i, row in enumerate(g["rows"]):
            text = row["raw"] or ""
            status = row["status"] if i else "First query"
            style = {"Same text":"same", "No result":"miss"}.get(status, "")
            page.append(f'<details><summary><b>{escape(row["word"])}</b> <em class="{style}">{status}</em>')
            if text:
                page.append(f' <small>{len(text):,} characters</small><div>{escape(text[:105])}{"…" if len(text)>105 else ""}</div>')
            page.append("</summary><section>" + escape(text or "No text returned.") + "</section></details>")
        page.append("</article><a href='#'>Back to languages</a>")
    (OUTDIR / "examples.html").write_text("".join(page))


if __name__ == "__main__":
    review()
