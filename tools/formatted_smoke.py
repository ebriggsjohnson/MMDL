"""Exercise rendered card comparisons and native expand/collapse in Qt WebEngine."""
import os
from tools.formatted_anki import DEST


def main():
    os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
    os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS","--disable-gpu")
    from PyQt6.QtWidgets import QApplication
    from PyQt6.QtWebEngineWidgets import QWebEngineView
    from PyQt6.QtCore import QTimer, QUrl
    app = QApplication(["cards"])
    view = QWebEngineView()
    view.resize(1100,740)
    view.show()
    todo = iter([(0,"french"), (1,"spanish"), (2,"chinese"), (3,"long"), (5,"original")])
    done = []

    def advance():
        step = next(todo,None)
        if not step:
            app.quit()
            return
        index, name = step
        def check(ok):
            if not ok:
                app.quit()
                return
            def grab():
                view.grab().save(str(DEST/(name+".png")))
                done.append(name)
                advance()
            QTimer.singleShot(260, grab)
        view.page().runJavaScript("""(() => {
            show(%d);
            const p=document.querySelector('main:not([hidden])'), d=p.querySelector('details');
            if(!p || !p.querySelector('.mmdl-entry') || document.documentElement.scrollWidth>innerWidth)return false;
            if(%d===3){
              if(!d || d.open)return false;
              const h=d.offsetHeight;
              d.querySelector('summary').click();
              if(!d.open || d.offsetHeight<=h)return false;
              d.querySelector('summary').click();if(d.open)return false;
            }
            return true
        })()"""%(index,index),check)

    view.loadFinished.connect(lambda ok: advance() if ok else app.quit())
    view.load(QUrl.fromLocalFile(str((DEST/"cards.html").resolve())))
    QTimer.singleShot(20000, app.quit)
    app.exec()
    assert len(done)==5, done
    print("Checked",done)


if __name__=="__main__":
    main()
