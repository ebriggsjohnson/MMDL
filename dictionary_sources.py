"""Dictionary identities and observed record directions for the tested versions."""

# Prefix meanings are bundle-specific. Never infer a reverse entry from a translation.
PAIRS = {
    "OxfordFrench": ("f", "fr"), "OxfordGerman": ("d", "de"),
    "OxfordSpanish": ("s", "es"), "OxfordRussian": ("r", "ru"),
    "OxfordItalian": ("i", "it"), "zh_CN-en.OCD": ("z", "zh"),
    "zh_TW-en.DrEye": ("z", "zh-Hant"), "ko-en.NewAce": ("k", "ko"),
}
for code in ("te gu ml da or hu yue hi ne hr ar pt pl ur ta kn sv no pa ms el vi th "
             "mr sk kk bn he fi ca sa nl cs tr id as uk").split():
    prefix = {"el": "g", "nl": "n"}.get(code, code[0])
    PAIRS[code + "-en.oup"] = (prefix, code)


def route(bundle, ident):
    if not bundle.startswith("com.apple.dictionary."):
        return "unknown"
    key = bundle.removeprefix("com.apple.dictionary.")
    if key == "ja-en.WISDOM":
        return {"WDEJ": "en-ja", "WDJE": "ja-en"}.get(ident[:4], "unknown")
    if key in ("yue-en.cp", "zh_HK-en.idioms.cp"):
        if ident.startswith("zh-en-"):
            return "yue-en" if key == "yue-en.cp" else "zh-Hant-en"
        return "unknown"
    prefix, _, suffix = ident.partition("_")
    if not suffix:
        return "unknown"
    if key == "fr-de.oup":
        return {"d": "de-fr", "f": "fr-de"}.get(prefix, "unknown")
    if key == "zhs-ja.Crown":
        return {"z": "zh-ja", "j": "ja-zh"}.get(prefix, "unknown")
    if key not in PAIRS:
        return "unknown"
    local, code = PAIRS[key]
    return {local: code + "-en", "e": "en-" + code}.get(prefix, "unknown")


SOURCES = {
    'New Oxford American Dictionary':
        ('com.apple.dictionary.NOAD', '2.6', ()),
    'Oxford American Writer’s Thesaurus':
        ('com.apple.dictionary.OAWT', '2.5', ()),
    'Oxford Dictionary of English':
        ('com.apple.dictionary.ODE', '2.6', ()),
    'Oxford Thesaurus of English':
        ('com.apple.dictionary.OTE', '2.5', ()),
    'Oxford-Hachette French Dictionary':
        ('com.apple.dictionary.OxfordFrench', '1.1', ('en-fr', 'fr-en')),
    'Oxford German Dictionary':
        ('com.apple.dictionary.OxfordGerman', '1.1', ('en-de', 'de-en')),
    'Oxford Paravia Il Dizionario inglese - italiano/italiano - inglese':
        ('com.apple.dictionary.OxfordItalian', '1.1', ('en-it', 'it-en')),
    'Oxford Russian Dictionary - Русско-Английский • Англо-Русский':
        ('com.apple.dictionary.OxfordRussian', '1.0', ('en-ru', 'ru-en')),
    'Gran Diccionario Oxford - Español-Inglés • Inglés-Español':
        ('com.apple.dictionary.OxfordSpanish', '1.1', ('en-es', 'es-en')),
    'Oxford Arabic Dictionary - عربي-إنجليزي • إنجليزي-عربي':
        ('com.apple.dictionary.ar-en.oup', '1.0', ('en-ar', 'ar-en')),
    'Oxford Assamese Dictionaries - অসমীয়া-ইংৰাজী • ইংৰাজী-অসমীয়া':
        ('com.apple.dictionary.as-en.oup', '1.0', ('en-as', 'as-en')),
    'Тълковен речник на съвременния български език':
        ('com.apple.dictionary.bg.oup', '1.0', ()),
    'Oxford Bengali Dictionaries - বাংলা-ইংরেজি • ইংরেজি-বাংলা':
        ('com.apple.dictionary.bn-en.oup', '1.0', ('en-bn', 'bn-en')),
    'Diccionari Català-Anglès':
        ('com.apple.dictionary.ca-en.oup', '1.0', ('en-ca', 'ca-en')),
    'Larousse Editorial Diccionari Manual de la llengua catalana':
        ('com.apple.dictionary.ca.oup', '1.0', ()),
    'Velký anglicko-český a česko-anglický slovník':
        ('com.apple.dictionary.cs-en.oup', '1.0', ('en-cs', 'cs-en')),
    'Praktisk Engelsk-Dansk Ordbog':
        ('com.apple.dictionary.da-en.oup', '1.0', ('en-da', 'da-en')),
    'Politikens Nudansk Ordbog':
        ('com.apple.dictionary.da.oup', '1.1', ()),
    'Duden-Wissensnetz deutsche Sprache':
        ('com.apple.dictionary.de.DDDSI', '1.1', ()),
    'Stavropoulos Oxford Greek-English Learners Dictionary':
        ('com.apple.dictionary.el-en.oup', '1.0', ('en-el', 'el-en')),
    'Λεξικό της κοινής νεοελληνικής':
        ('com.apple.dictionary.el.oup', '1.0', ()),
    'Larousse Editorial Diccionario General de la Lengua Española':
        ('com.apple.dictionary.es.DGLEV', '1.1', ()),
    'MOT sanakirja suomi-englanti, englanti-suomi':
        ('com.apple.dictionary.fi-en.oup', '1.0', ('en-fi', 'fi-en')),
    'PONS Großwörterbuch Französisch Deutsch':
        ('com.apple.dictionary.fr-de.oup', '1.0', ('de-fr', 'fr-de')),
    'Multidictionnaire de la langue française':
        ('com.apple.dictionary.fr.Multi', '1.1', ()),
    'Oxford Gujarati Dictionaries - ગુજરાતી-અંગ્રેજી • અંગ્રેજી-ગુજરાતી':
        ('com.apple.dictionary.gu-en.oup', '1.0', ('en-gu', 'gu-en')),
    'Oxford Hebrew Dictionary | מילון עברי-אנגלי דו-לשוני ':
        ('com.apple.dictionary.he-en.oup', '1.0', ('en-he', 'he-en')),
    'מילון אבן-שושן מחודש ומותאם לשנות האלפיים':
        ('com.apple.dictionary.he.oup', '1.1', ()),
    'Oxford Hindi Dictionaries - हिन्दी-अंग्रेज़ी • अंग्रेज़ी-हिन्दी':
        ('com.apple.dictionary.hi-en.oup', '1.0', ('en-hi', 'hi-en')),
    'राजपाल हिन्दी शब्दकोश':
        ('com.apple.dictionary.hi.oup', '1.3', ()),
    'Praktický Anglicko-Chorvatský Slovník':
        ('com.apple.dictionary.hr-en.oup', '1.0', ('en-hr', 'hr-en')),
    'Hrvatski Enciklopedijski Rječnik':
        ('com.apple.dictionary.hr.oup', '1.0', ()),
    'Magay Tamás szótár - Magyar-Angol • Angol-Magyar':
        ('com.apple.dictionary.hu-en.oup', '1.0', ('en-hu', 'hu-en')),
    'Magyar értelmező szótár továbbfejlesztett adatbázis':
        ('com.apple.dictionary.hu.oup', '1.0', ()),
    'Oxford Study Indonesian Dictionary - Inggris-Indonesia • Indonesia-Inggris':
        ('com.apple.dictionary.id-en.oup', '1.0', ('en-id', 'id-en')),
    'Dizionario italiano da un affiliato di Oxford University Press':
        ('com.apple.dictionary.it.Devoto-Oli', '1.1', ()),
    'ウィズダム英和辞典 / ウィズダム和英辞典':
        ('com.apple.dictionary.ja-en.WISDOM', '1.1', ('en-ja', 'ja-en')),
    'スーパー大辞林':
        ('com.apple.dictionary.ja.Daijirin', '1.3', ()),
    'Оксфорд Қазақ Cөздігі':
        ('com.apple.dictionary.kk-en.oup', '1.0', ('en-kk', 'kk-en')),
    'Oxford Kannada Dictionaries - ಇಂಗ್ಲಿಷ್-ಕನ್ನಡ • ಕನ್ನಡ-ಇಂಗ್ಲಿಷ್':
        ('com.apple.dictionary.kn-en.oup', '1.0', ('en-kn', 'kn-en')),
    '뉴에이스 영한사전 / 뉴에이스 한영사전':
        ('com.apple.dictionary.ko-en.NewAce', '1.1', ('en-ko', 'ko-en')),
    '뉴에이스 국어사전':
        ('com.apple.dictionary.ko.NewAce', '1.2', ()),
    'Oxford Malayalam Dictionaries - മലയാളം-ഇംഗ്ലീഷ് • ഇംഗ്ലീഷ്-മലയാളം':
        ('com.apple.dictionary.ml-en.oup', '1.0', ('en-ml', 'ml-en')),
    'Oxford Marathi Dictionaries - इंग्रजी-मराठी • मराठी-इंग्रजी':
        ('com.apple.dictionary.mr-en.oup', '1.0', ('en-mr', 'mr-en')),
    'Kamus Dwibahasa Melayu/Inggeris - English/Malay Bilingual Dictionary, Oxford Fajar':
        ('com.apple.dictionary.ms-en.oup', '1.0', ('en-ms', 'ms-en')),
    'Kamus Komprehensif Bahasa Melayu - Malay Monolingual Dictionary, Oxford Fajar':
        ('com.apple.dictionary.ms.oup', '1.0', ()),
    'Oxford Nepali Dictionaries - अङ्ग्रेजी-नेपाली • नेपाली-अङ्ग्रेजी':
        ('com.apple.dictionary.ne-en.oup', '1.0', ('en-ne', 'ne-en')),
    'Prisma Handwoordenboek Engels':
        ('com.apple.dictionary.nl-en.oup', '1.1', ('en-nl', 'nl-en')),
    'Prisma woordenboek Nederlands':
        ('com.apple.dictionary.nl.Prisma', '1.1', ()),
    'Engelsk Ordbok':
        ('com.apple.dictionary.no-en.oup', '1.0', ('en-no', 'no-en')),
    'Norsk Ordbok':
        ('com.apple.dictionary.no.oup', '1.1', ()),
    'Oxford Odia Dictionaries - ଇଂରାଜୀ-ଓଡ଼ିଆ • ଓଡ଼ିଆ-ଇଂରାଜୀ':
        ('com.apple.dictionary.or-en.oup', '1.0', ('en-or', 'or-en')),
    'Oxford Punjabi Dictionaries - ਪੰਜਾਬੀ ਅੰਗਰੇਜ਼ੀ ਕੋਸ਼ • پنجابی انگریزی لغت':
        ('com.apple.dictionary.pa-en.oup', '1.0', ('en-pa', 'pa-en')),
    'Oxford PWN Polish-English Dictionary / Wielki słownik polsko-angielski':
        ('com.apple.dictionary.pl-en.oup', '1.0', ('en-pl', 'pl-en')),
    'Uniwersalny słownik języka polskiego':
        ('com.apple.dictionary.pl.oup', '1.0', ()),
    'Oxford Portuguese Dictionary - Português-Inglês • Inglês-Português':
        ('com.apple.dictionary.pt-en.oup', '1.0', ('en-pt', 'pt-en')),
    'Dicionário de Português licenciado para Oxford University Press':
        ('com.apple.dictionary.pt.oup', '1.1', ()),
    'Dicţionarul explicativ al limbii române':
        ('com.apple.dictionary.ro.oup', '1.0', ()),
    'Толковый словарь русского языка':
        ('com.apple.dictionary.ru.oup', '1.1', ()),
    'Oxford Sanskrit Dictionaries - आङ्ग्ल-संस्कृतम् • संस्कृतम्-आङ्ग्ल':
        ('com.apple.dictionary.sa-en.oup', '1.0', ('en-sa', 'sa-en')),
    'Veľký Anglicko-Slovenský Slovník':
        ('com.apple.dictionary.sk-en.oup', '1.0', ('en-sk', 'sk-en')),
    'NE Nationalencyklopedin AB Professional English-Swedish / Svensk-Engelska':
        ('com.apple.dictionary.sv-en.oup', '1.0', ('en-sv', 'sv-en')),
    'NE Ordbok':
        ('com.apple.dictionary.sv.oup', '1.1', ()),
    'Oxford Tamil Dictionaries - தமிழ்-ஆங்கிலம் • ஆங்கிலம்-தமிழ்':
        ('com.apple.dictionary.ta-en.oup', '1.0', ('en-ta', 'ta-en')),
    'Oxford Telugu Dictionaries - తెలుగు-ఇంగ్లీష్ • ఇంగ్లీష్-తెలుగు':
        ('com.apple.dictionary.te-en.oup', '1.0', ('en-te', 'te-en')),
    'พจนานุกรมอังกฤษ-ไทย & ไทย-อังกฤษ ฉบับทันสมัยและสมบูรณ์ที่สุด':
        ('com.apple.dictionary.th-en.oup', '1.0', ('en-th', 'th-en')),
    'พจนานุกรมไทย ฉบับทันสมัยและสมบูรณ์':
        ('com.apple.dictionary.th.oup', '1.1', ()),
    'Oxford Turkish Dictionary - Türkçe-İngilizce • İngilizce-Türkçe':
        ('com.apple.dictionary.tr-en.oup', '1.0', ('en-tr', 'tr-en')),
    'Arkadaş Türkçe Sözlük':
        ('com.apple.dictionary.tr.oup', '1.1', ()),
    'Українсько-Англійський Словник':
        ('com.apple.dictionary.uk-en.oup', '1.0', ('en-uk', 'uk-en')),
    'Oxford Urdu Dictionaries - اردو۔انگریزی • انگریزی-اردو':
        ('com.apple.dictionary.ur-en.oup', '1.0', ('en-ur', 'ur-en')),
    'Từ điển Lạc Việt':
        ('com.apple.dictionary.vi-en.oup', '1.0', ('en-vi', 'vi-en')),
    'Từ Điển Tiếng Việt':
        ('com.apple.dictionary.vi.oup', '1.0', ()),
    '英譯廣東口語詞典':
        ('com.apple.dictionary.yue-en.cp', '1.0', ('yue-en',)),
    '牛津粵英雙語詞典':
        ('com.apple.dictionary.yue-en.oup', '1.0', ('en-yue', 'yue-en')),
    '牛津英汉汉英词典':
        ('com.apple.dictionary.zh_CN-en.OCD', '1.1', ('en-zh', 'zh-en')),
    '现代汉语规范词典':
        ('com.apple.dictionary.zh_CN.SDCC', '1.1', ()),
    '汉语成语词典':
        ('com.apple.dictionary.zh_CN.idioms', '1.0', ()),
    '现代汉语同义词典':
        ('com.apple.dictionary.zh_CN.thes', '1.0', ()),
    '漢英對照成語詞典':
        ('com.apple.dictionary.zh_HK-en.idioms.cp', '1.0', ('zh-Hant-en',)),
    '商務新詞典（全新版）':
        ('com.apple.dictionary.zh_HK.common', '1.0', ()),
    '譯典通英漢雙向字典':
        ('com.apple.dictionary.zh_TW-en.DrEye', '1.0', ('en-zh-Hant', 'zh-Hant-en')),
    '五南國語活用辭典':
        ('com.apple.dictionary.zh_TW.wn', '1.1', ()),
    '超級クラウン中日辞典 / クラウン日中辞典':
        ('com.apple.dictionary.zhs-ja.Crown', '1.0', ('zh-ja', 'ja-zh')),
}


# Restrict the menu to field types observed in each supported version.
FIELD_EXCEPTIONS = {
    'pronunciation': (True, {
        'OAWT', 'OTE', 'bg.oup', 'ca.oup', 'es.DGLEV',
        'hi.oup', 'id-en.oup', 'pl.oup',
    }),
    'pos': (True, {
        'yue-en.cp', 'zh_CN.idioms', 'zh_CN.thes', 'zh_HK-en.idioms.cp', 'zh_HK.common',
    }),
    'definitions': (True, {
        'OAWT', 'OTE',
    }),
    'examples': (True, {
        'gu-en.oup', 'hi.oup', 'ms-en.oup', 'yue-en.cp', 'zh_HK-en.idioms.cp',
        'zh_TW.wn',
    }),
    'example_translation': (False, {
        'OxfordFrench', 'OxfordGerman', 'OxfordItalian', 'OxfordRussian', 'OxfordSpanish',
        'ar-en.oup', 'ca-en.oup', 'cs-en.oup', 'da-en.oup', 'el-en.oup',
        'fi-en.oup', 'fr-de.oup', 'he-en.oup', 'hi-en.oup', 'hr-en.oup',
        'hu-en.oup', 'id-en.oup', 'ja-en.WISDOM', 'kk-en.oup', 'ko-en.NewAce',
        'mr-en.oup', 'ne-en.oup', 'nl-en.oup', 'no-en.oup', 'or-en.oup',
        'pa-en.oup', 'pl-en.oup', 'pt-en.oup', 'sa-en.oup', 'sk-en.oup',
        'sv-en.oup', 'te-en.oup', 'th-en.oup', 'tr-en.oup', 'uk-en.oup',
        'vi-en.oup', 'yue-en.oup', 'zh_CN-en.OCD', 'zh_TW-en.DrEye', 'zhs-ja.Crown',
    }),
    'definition_reading': (False, {
        'zh_CN-en.OCD', 'zhs-ja.Crown',
    }),
    'example_reading': (False, {
        'zh_CN-en.OCD', 'zhs-ja.Crown',
    }),
    'english_gloss': (False, {'zhs-ja.Crown'}),
    'synonyms': (False, {
        'OAWT', 'OTE', 'as-en.oup', 'bn-en.oup', 'ca.oup',
        'da.oup', 'de.DDDSI', 'el.oup', 'es.DGLEV', 'fr.Multi',
        'hi-en.oup', 'hr.oup', 'kn-en.oup', 'ml-en.oup', 'mr-en.oup',
        'pa-en.oup', 'pt.oup', 'ta-en.oup', 'te-en.oup', 'th-en.oup',
        'tr.oup', 'vi-en.oup', 'vi.oup', 'zh_CN.idioms', 'zh_CN.thes',
        'zh_HK.common', 'zh_TW-en.DrEye', 'zhs-ja.Crown',
    }),
    'inflections': (True, {
        'OAWT', 'OTE', 'de.DDDSI',
        'gu-en.oup', 'he.oup', 'id-en.oup',
        'ms.oup', 'th.oup',
        'vi-en.oup', 'vi.oup', 'yue-en.cp', 'zh_CN.SDCC', 'zh_CN.idioms',
        'zh_CN.thes', 'zh_HK-en.idioms.cp', 'zh_HK.common', 'zh_TW.wn', 'zhs-ja.Crown',
    }),
    'variants': (True, {
        'ro.oup', 'th.oup', 'yue-en.cp', 'zh_CN.thes', 'zh_HK-en.idioms.cp',
        'zh_TW-en.DrEye', 'zh_TW.wn',
    }),
    'references': (True, {
        'ca.oup', 'it.Devoto-Oli', 'sa-en.oup', 'th.oup', 'yue-en.cp',
        'zh_CN.thes', 'zh_TW.wn',
    }),
    'usage_notes': (True, {
        'ar-en.oup', 'bg.oup', 'id-en.oup', 'pl-en.oup', 'pt-en.oup',
        'sv.oup', 'th-en.oup', 'zh_CN.idioms', 'zh_HK-en.idioms.cp', 'zh_TW-en.DrEye',
    }),
    'origin': (True, {
        'OxfordFrench', 'OxfordGerman', 'OxfordItalian', 'OxfordRussian', 'OxfordSpanish',
        'ar-en.oup', 'ca-en.oup', 'ca.oup', 'cs-en.oup', 'fi-en.oup',
        'fr-de.oup', 'fr.Multi', 'gu-en.oup', 'he-en.oup', 'hr-en.oup',
        'hu-en.oup', 'id-en.oup', 'kk-en.oup', 'ms-en.oup', 'pl-en.oup',
        'pt-en.oup', 'ru.oup', 'sa-en.oup', 'sk-en.oup', 'sv-en.oup',
        'ta-en.oup', 'te-en.oup', 'tr-en.oup', 'uk-en.oup', 'yue-en.cp',
        'zh_CN-en.OCD', 'zh_CN.idioms', 'zh_CN.thes', 'zh_TW-en.DrEye', 'zh_TW.wn',
    }),
    'labels': (True, {
        'ja.Daijirin', 'zh_CN.idioms', 'zh_CN.thes', 'zh_TW.wn',
    }),
    'phrases': (True, {
        'fi-en.oup', 'gu-en.oup', 'hu-en.oup', 'it.Devoto-Oli',
        'no.oup', 'th.oup',
        'tr-en.oup', 'vi.oup', 'yue-en.cp', 'zh_CN.idioms', 'zh_CN.thes',
        'zh_HK-en.idioms.cp', 'zh_HK.common', 'zh_TW.wn',
    }),
    'ipa': (False, {
        'NOAD', 'ODE',
    }),
    'other': (True, {
        'yue-en.cp',
    }),
}


def supports(bundle, part):
    exclude, names = FIELD_EXCEPTIONS.get(part, (True, ()))
    # For common fields the table lists exceptions. For rare fields it lists
    # the only sources known to provide them.
    listed = bundle.removeprefix("com.apple.dictionary.") in names
    return not listed if exclude else listed
