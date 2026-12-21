"""Build and import the package without relying on the source checkout."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import zipfile

ROOT = Path(__file__).parents[1]


def test_package_is_self_contained(tmp_path):
    spec = importlib.util.spec_from_file_location("build_package", ROOT / "build_package.py")
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    path = builder.build_package(tmp_path / "addon.ankiaddon")
    with zipfile.ZipFile(path) as archive:
        assert archive.testzip() is None
        names = archive.namelist()
        assert sorted(names) == sorted(set(builder.RUNTIME_FILES))
        assert archive.read("LICENSE") == (ROOT / "LICENSE").read_bytes()
        for notice in ["LICENSE.txt", "NOTICE.txt"]:
            assert archive.read("vendor/opencc/" + notice)
        assert not any(name.startswith(("tools/", "datasets/", "dist/", ".")) for name in names)
        assert "meta.json" not in names
        assert not any("__pycache__" in name or name.startswith("tests/") for name in names)
        assert json.loads(archive.read("manifest.json"))["package"] == "mmdl"
        archive.extractall(tmp_path / "123456789")
    script = """
import importlib
import sys
from unittest.mock import MagicMock
for name in ["aqt", "aqt.qt", "aqt.utils", "aqt.gui_hooks"]:
    sys.modules[name] = MagicMock()
sys.path.insert(0, sys.argv[1])
package = importlib.import_module("123456789")
convert = importlib.import_module("123456789.convert")
assert convert.to_traditional("学习") == "學習"
assert convert.to_simplified("學習") == "学习"
for module in ("editor", "lookup", "gui", "structured_lookup", "dict_lookup"):
    importlib.import_module("123456789." + module)
"""
    subprocess.run([sys.executable, "-I", "-c", script, str(tmp_path)],
                   check=True, capture_output=True, text=True)
