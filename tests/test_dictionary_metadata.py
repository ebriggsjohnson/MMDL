"""Installed content and language detection are independent of parser packs."""
import plistlib
from unittest.mock import Mock

from dictionary_metadata import read_dictionary_metadata, language_name
from dict_lookup import MacOSDictionary


def test_placeholder_bundle_is_not_installed(tmp_path):
    contents = tmp_path / 'Contents'
    contents.mkdir()
    (contents / 'Info.plist').write_bytes(plistlib.dumps({'CFBundleName': 'Placeholder'}))
    assert read_dictionary_metadata(tmp_path) is None
    resources = contents / 'Resources'
    resources.mkdir()
    (resources / 'Body.data').touch()
    assert read_dictionary_metadata(tmp_path) is None


def test_installed_bilingual_metadata_without_any_curated_pack(tmp_path):
    resources = tmp_path / 'Contents/Resources'
    resources.mkdir(parents=True)
    (resources / 'Body.data').write_bytes(b'entry data')
    info = {'DCSDictionaryPrimaryLanguage': 'zh_CN', 'DCSDictionaryLanguages': [
        {'DCSDictionaryIndexLanguage': 'zh_CN', 'DCSDictionaryDescriptionLanguage': 'zh_CN'},
        {'DCSDictionaryIndexLanguage': 'en', 'DCSDictionaryDescriptionLanguage': 'zh_CN'},
    ]}
    (tmp_path / 'Contents/Info.plist').write_bytes(plistlib.dumps(info))
    assert read_dictionary_metadata(tmp_path)['language'] == 'Chinese (Simplified) / English'


def test_unknown_metadata_is_not_guessed(tmp_path):
    resources = tmp_path / 'Contents/Resources'
    resources.mkdir(parents=True)
    (resources / 'Body.data').write_bytes(b'entry data')
    (tmp_path / 'Contents/Info.plist').write_bytes(plistlib.dumps({}))
    assert read_dictionary_metadata(tmp_path)['language'] == 'Not provided by dictionary'
    assert language_name('xx_Latn') == 'xx_Latn'
    assert language_name('zh-Hant') == 'Chinese (Traditional)'
    assert language_name('fr') == 'French'


def test_catalogue_entries_without_content_are_filtered_and_collection_released():
    backend = MacOSDictionary.__new__(MacOSDictionary)
    backend._has_private_api = True
    backend._cs = Mock()
    backend._cf = Mock()
    backend._cs.DCSCopyAvailableDictionaries.return_value = 99
    backend._cf_collection_to_list = Mock(return_value=[1, 2, 3])
    backend._dictionary_metadata = Mock(side_effect=[None, {'language': 'French', 'path': '/installed'}, None])
    backend._cfstring_to_python = Mock(side_effect=['French Dictionary', 'French'])
    assert backend.list_dictionaries() == [('French Dictionary', 'French')]
    backend._cf.CFRelease.assert_called_once_with(99)


def test_localized_dictionary_requires_nonempty_body(tmp_path):
    folder = tmp_path / "Contents/Resources/en.lproj"
    folder.mkdir(parents=True)
    (tmp_path / "Contents/Info.plist").write_bytes(plistlib.dumps({}))
    body = folder / "Body.data"
    body.touch()
    assert read_dictionary_metadata(tmp_path) is None
    body.write_bytes(b"entry")
    assert read_dictionary_metadata(tmp_path)["path"] == str(tmp_path)


def test_language_setup_filters_and_recommends_by_pair():
    from dictionary_metadata import language_choices, suggest_fields
    from packs import recommended_sources
    choices = language_choices([
        {"name": "Pair", "language": "French / English"},
        {"name": "Disabled", "language": "French"},
        {"name": "Other", "language": "Not provided by dictionary"},
    ], {"Disabled": {"enabled": False}})
    assert choices == {"French": {"English": ["Pair"]}, "English": {"French": ["Pair"]}}
    assert recommended_sources(["A", "New Oxford American Dictionary"])[0] == "New Oxford American Dictionary"
    assert suggest_fields(["Back", "Front", "Word", "Definition"]) == ("Word", "Definition")
    assert suggest_fields(["Unknown", "Tags"]) == (None, None)
    assert language_name("pa") == "Punjabi"
    assert language_name("yue") == "Cantonese"


def test_catalog_is_language_first_and_excludes_only_apple_glossary():
    from dictionary_metadata import dictionary_catalog, display_languages, language_choices
    entries = [
        dict(name="A", language="Catalan / English"),
        dict(name="B", language="Spanish / French"),
        dict(name="C", language="Spanish"),
        dict(name="D", language="English / Spanish"),
        dict(name="E", language="Japanese", bundle_id="com.apple.dictionary.AppleDictionary"),
        dict(name="F", language="Japanese", bundle_id="com.apple.dictionary.ja.Daijirin"),
        dict(name="Apple Dictionary", language="English"),
        dict(name="G", language="Not provided by dictionary"),
    ]
    result = dictionary_catalog(entries)
    assert [item["name"] for item in result] == ["D", "C", "B", "F", "A", "G"]
    assert display_languages(result[0]) == ["Spanish", "English"]
    assert language_choices(entries, {})["Japanese"]["Japanese"] == ["F"]
    assert "English" not in language_choices(entries, {})["English"]


def test_bundle_identifier_is_available_even_with_localized_title(tmp_path):
    folder = tmp_path / "Contents/Resources"
    folder.mkdir(parents=True)
    (folder / "Body.data").write_bytes(b"data")
    (folder.parent / "Info.plist").write_bytes(plistlib.dumps({"CFBundleIdentifier": "example.dictionary"}))
    assert read_dictionary_metadata(tmp_path)["bundle_id"] == "example.dictionary"
