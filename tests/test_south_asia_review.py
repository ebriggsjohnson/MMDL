"""Synthetic Oxford South Asian compound and derivative layouts."""
from xml.etree import ElementTree as ET

import pytest

from structured import extract


@pytest.mark.parametrize("lang,block,section,group,title", [
    ("hi", "cb", "csec", "cwg", "cw"),
    ("bn", "drvb", "drvsec", "drvg", "drv"),
])
def test_separate_subentry_translations(lang, block, section, group, title):
    root = ET.fromstring(f"""<entry>
        <span class="hwg"><span class="hw">sample</span></span>
        <span class="gramb"><span class="ps">noun</span>
          <span class="semb"><span class="trg"><span class="trans">primary</span></span></span>
        </span>
        <span class="{block}"><span class="{section}">
          <span class="{group}"><span class="{title}">related expression</span></span>
          <span class="gramb"><span class="ps">verb</span>
            <span class="semb"><span class="trg"><span class="trans">secondary</span></span></span>
          </span>
        </span></span>
    </entry>""")
    article = extract(root, f"com.apple.dictionary.{lang}-en.oup")
    assert article.values("definitions") == ["primary"]
    assert article.values("pos") == ["noun"]
    assert any("related expression" in value and "secondary" in value
               for value in article.values("phrases"))
    assert article.visible() == "".join(root.itertext())
