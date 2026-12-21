"""Tests for dictionary selection without loading macOS frameworks."""

from unittest.mock import Mock

from dict_lookup import MacOSDictionary


def _dictionary(selected=None, has_private_api=True):
    dictionary = MacOSDictionary.__new__(MacOSDictionary)
    dictionary._selected_dict_name = selected
    dictionary._has_private_api = has_private_api
    dictionary._lookup_in_dict = Mock()
    dictionary._lookup_all = Mock()
    return dictionary


def test_selected_dictionary_does_not_fall_back_to_all_dictionaries():
    dictionary = _dictionary("现代汉语规范词典")
    dictionary._lookup_in_dict.return_value = None
    dictionary._lookup_all.return_value = "entry from another dictionary"

    assert dictionary.lookup("亲眼目睹") is None
    dictionary._lookup_in_dict.assert_called_once_with(
        "亲眼目睹", "现代汉语规范词典"
    )
    dictionary._lookup_all.assert_not_called()


def test_selected_dictionary_without_private_api_returns_no_result():
    dictionary = _dictionary("现代汉语规范词典", has_private_api=False)
    dictionary._lookup_all.return_value = "entry from another dictionary"

    assert dictionary.lookup("亲眼目睹") is None
    dictionary._lookup_in_dict.assert_not_called()
    dictionary._lookup_all.assert_not_called()


def test_no_selection_searches_all_active_dictionaries():
    dictionary = _dictionary()
    dictionary._lookup_all.return_value = "entry"

    assert dictionary.lookup("亲眼目睹") == "entry"
    dictionary._lookup_all.assert_called_once_with("亲眼目睹")
    dictionary._lookup_in_dict.assert_not_called()


def test_exact_match_wins_and_ambiguous_substrings_are_rejected():
    dictionary = _dictionary()
    dictionary._dict_cache = {}
    dictionary._cs = Mock()
    dictionary._cf = Mock()
    dictionary._cs.DCSCopyAvailableDictionaries.return_value = 99
    dictionary._cf_collection_to_list = lambda collection: [1, 2]
    dictionary._cs.DCSDictionaryGetName.side_effect = {1: "Oxford Plus", 2: "Oxford"}.get
    dictionary._cfstring_to_python = str
    assert dictionary._get_dict_ref_by_name("Ox", partial=True) is None
    assert dictionary._get_dict_ref_by_name("Oxford", partial=True) == 2
    assert dictionary._get_dict_ref_by_name("Oxford", partial=True) == 2
    dictionary._cf.CFRetain.assert_called_once_with(2)
    assert dictionary._cf.CFRelease.call_count == 2
    release = dictionary._cf.CFRelease
    del dictionary
    import gc
    gc.collect()
    release.assert_called_with(2)

def test_missing_saved_name_cannot_reuse_a_cli_substring_match():
    dictionary = _dictionary()
    dictionary._dict_cache = {}
    dictionary._cs = Mock()
    dictionary._cf = Mock()
    dictionary._cf_collection_to_list = lambda collection: [1]
    dictionary._cs.DCSDictionaryGetName.return_value = "Sample Plus"
    dictionary._cfstring_to_python = str
    assert dictionary._get_dict_ref_by_name("Sample", partial=True) == 1
    assert dictionary._get_dict_ref_by_name("Sample") is None
    assert dictionary._get_dict_ref_by_name("Sample Plus") == 1


def test_cli_lists_only_dictionary_specific_recipes_as_curated(monkeypatch, capsys):
    from cli import _list_dicts
    dictionary = Mock()
    dictionary.list_dictionaries.return_value = [
        ("Synthetic", "Test"), ("New Oxford American Dictionary", "NOAD")]
    monkeypatch.setattr("dict_lookup.MacOSDictionary", lambda: dictionary)
    _list_dicts()
    assert capsys.readouterr().out.splitlines()[1:] == [
        "  New Oxford American Dictionary (NOAD) [curated]", "  Synthetic (Test)"]
