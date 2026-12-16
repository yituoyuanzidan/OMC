
import os
import sys
import time
import traceback

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QTimer

ERRORS = []


def _hook(etype, value, tb):
    ERRORS.append("".join(traceback.format_exception(etype, value, tb)))


sys.excepthook = _hook

app = QApplication([])

from core.config import Config
from ui.main_window import MainWindow

cfg = Config()
w = MainWindow(cfg)
w.resize(1366, 820)
w.show()
app.processEvents()

stack = getattr(w, "stack", None)
pages = []
if stack is not None:
    for i in range(stack.count()):
        sw = stack.widget(i)
        pages.append((i, type(sw).__name__ if sw is not None else "None", sw))

print("pages=%d" % len(pages))

for idx, name, sw in pages:
    if sw is None:
        continue
    t0 = time.time()
    try:
        stack.setCurrentIndex(idx)
        app.processEvents()
    except Exception:
        ERRORS.append("switch %d %s\n%s" % (idx, name, traceback.format_exc()))

    target = getattr(sw, "widget", lambda: sw)()
    for meth in ("refresh", "reload", "_refresh", "_reload", "load", "_load",
                 "reload_list", "_fill_list"):
        fn = getattr(target, meth, None)
        if callable(fn):
            try:
                fn()
                app.processEvents()
            except TypeError:
                pass
            except Exception:
                ERRORS.append("%s.%s\n%s" % (name, meth, traceback.format_exc()))
            break
    print("  [%d] %-22s %.2fs" % (idx, name, time.time() - t0))


try:
    from ui.account_page import AccountPage
    import core.avatar as _av
    for nm in ("", "?", "wemmkin", "测试名字", "a" * 200,
               "\U0001f600", "\u3000", "   "):
        try:
            _av.default_color(nm)
        except Exception:
            ERRORS.append("default_color(%r)\n%s" % (nm, traceback.format_exc()))
except Exception:
    ERRORS.append("avatar probe\n%s" % traceback.format_exc())

QTimer.singleShot(0, app.quit)
app.exec_()

print("---- RESULT ----")
print("FAIL=%d" % len(ERRORS))
for e in ERRORS[:10]:
    print(e.strip()[-900:])
    print("-" * 40)
