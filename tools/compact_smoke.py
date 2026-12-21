"""Run the demo locally in Qt WebEngine, then import its TSV in disposable Anki."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.compact_import import verify

TEST = """
(() => {
 const choose = (id,val,event) => {
    el(id).value = val;
    el(id).dispatchEvent(new Event(event));
 };
 if (!el('download').disabled) throw Error('enabled empty export');
 choose('search','打','input');
 const i=cards.findIndex(c=>c.word==='打');
 el('words').querySelector('[data-i="'+i+'"]').click();
 choose('filter','beat','input');
 el('choices').querySelector('button').click();
 if(!el('preview').textContent.includes('beat')) throw Error('selection');
 el('approve').click();
 if(!tsv().includes('beat') || tsv().includes('dozen')) throw Error('wrong sense');
 choose('search','','input');choose('mode','done','change');
 el('remove').click();
 if(approved.size!==0) throw Error('undo');
 el('single').click();
 if(approved.size!==data.counts.one || cards.some(c=>c.options.length>1 && approved.has(c.word)))
    throw Error('unexpected bulk selection');
 const pending=visible().length;
 choose('mode','todo','change');
 for (let n=0;n<pending;n++) el('approve').click();
 if(approved.size!==cards.length) throw Error('missing approvals');
 return tsv();
})()
"""


def main():
    os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
    os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS","--disable-gpu")
    from PyQt6.QtWidgets import QApplication
    from PyQt6.QtWebEngineWidgets import QWebEngineView
    from PyQt6.QtCore import QTimer, QUrl
    app = QApplication(["compact-review"])
    folder = Path("datasets/universal/context").resolve()
    view = QWebEngineView()
    view.resize(1160, 900)
    view.show()
    export = []

    def receive(value):
        export.append(value)
        app.quit()

    def check():
        view.grab().save(str(folder / "preview.png"))
        view.page().runJavaScript(TEST, receive)

    view.loadFinished.connect(lambda ok: QTimer.singleShot(500, check) if ok else app.quit())
    view.load(QUrl.fromLocalFile(str(folder / "compact.html")))
    QTimer.singleShot(30000, app.quit)
    app.exec()
    assert export and export[0], "Page interaction failed"
    with TemporaryDirectory() as temp:
        tsv = Path(temp) / "review.tsv"
        tsv.write_text(export[0])
        verify(tsv)


if __name__ == "__main__":
    main()
