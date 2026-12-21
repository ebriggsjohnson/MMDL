"""Exercise Anki's installer, numeric package names and config-preserving upgrades."""
import importlib
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import anki.lang
import aqt
from aqt.addons import AddonManager, InstallOk
from aqt.qt import QAction, QApplication

app = QApplication([])
anki.lang.set_lang("en_US")
with TemporaryDirectory() as temp:
    pm = aqt.ProfileManager(Path(temp))
    pm.setupMeta()
    try:
        pm.setLang("en_US")
        mw = SimpleNamespace(pm=pm, form=SimpleNamespace(actionAdd_ons=QAction()))
        manager = AddonManager(mw)
        mw.addonManager = manager
        aqt.mw = mw
        folder = Path(manager.addonsFolder())
        if not folder.parent.samefile(temp):
            raise RuntimeError("Refusing to install outside the temporary profile")
        for name in ("mmdl", "123456789"):
            manifest = None if name == "mmdl" else {"package": name, "name": "Test"}
            result = manager.install(sys.argv[1], manifest=manifest)
            assert isinstance(result, InstallOk) and result.compatible, result
            package = importlib.import_module(name)
            assert Path(package.__file__).samefile(folder / name / "__init__.py")
            editor = importlib.import_module(name + ".editor")
            cfg = editor._cfg()
            assert cfg["auto_generate"] and not cfg["overwrite_existing"] and not cfg["note_types"]
            editor.set_auto_enabled(False)
            assert not manager.getConfig(name)["auto_generate"]
            result = manager.install(sys.argv[1], manifest=manifest)
            assert isinstance(result, InstallOk) and result.compatible, result
            assert not editor.is_auto_enabled()
            print("Installed, imported and preserved settings on reinstall:", name)
    finally:
        pm.db.close()
