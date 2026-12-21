from xml.etree import ElementTree as ET

from tools.compact_review import senses
from tools.context_lab import features


def test_compact_preserves_scope_and_skips_unpaired_examples():
    root = ET.fromstring("""<entry><i class="hwg"><i class="ph">sound</i></i>
        <i class="gramb"><i class="ps">noun</i><i class="semb">
        <i class="trans">one</i><i class="trans">two</i><i class="trans">three</i>
        <i class="exg"><i class="ex">source only</i></i>
        <i class="exg"><i class="trans">translation only</i></i></i>
        <i class="semb"><i class="gl">[used to explain]</i>
        <i class="exg"><i class="ex">word</i><i class="trans">target</i></i></i></i></entry>""")
    a, b = senses(root)
    assert a["meaning"] == "one · two" and a["extra"] == ["three"]
    assert not a["example"] and b["usage"] and b["example"] == ("word", "target")
    assert a["pos"] == b["pos"] == "noun" and a["reading"] == "sound"


def test_masked_context_omits_word_and_rejects_repeated_targets():
    assert features("I like blue birds", "blue") == features("I like red birds", "red")
    assert not features("blue blue", "blue")
