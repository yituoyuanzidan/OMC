
import os
import sys
import types

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QApplication, QFrame, QScrollArea, QSizePolicy,
                               QWidget)

app = QApplication(sys.argv)

PASS, FAIL = [], []


def chk(name, ok, info=""):
    (PASS if ok else FAIL).append(name)
    print(("PASS " if ok else "FAIL ") + name + ("  " + info if info else ""))



from core.config import Config
from ui.toolbox_page import ToolboxPage


class Host(QWidget):
    def __init__(self):
        super().__init__()
        self.config = Config()
        self.cfg = self.config
        self.ms_account = None
        self.account_name = "Player"
        self.versions = []
        self.pages = {}

    def toast(self, *a, **k):
        pass

    def go_page(self, *a, **k):
        pass

    def current_version(self):
        return ""

    def open_folder(self, *a, **k):
        pass


for w_width, w_height in ((1920, 1000), (1600, 900), (1366, 768), (1024, 700)):
    host = Host()
    host.resize(w_width, w_height)
    tb = ToolboxPage(host)
    sa = QScrollArea()
    sa.setWidgetResizable(True)
    sa.setFrameShape(QFrame.NoFrame)
    sa.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
    sa.setWidget(tb)
    sa.resize(w_width, w_height)
    sa.show()
    app.processEvents()
    vw = sa.viewport().width()

    bar = tb.tabs.tabBar()
    chk("tabbar_zero_%d" % w_width, bar.size().width() <= 1 and bar.size().height() <= 1,
        "bar=%dx%d" % (bar.size().width(), bar.size().height()))
    chk("tabs_policy_ignored_%d" % w_width,
        tb.tabs.sizePolicy().horizontalPolicy() == QSizePolicy.Ignored,
        str(tb.tabs.sizePolicy().horizontalPolicy()))
    chk("page_fits_%d" % w_width, tb.width() <= vw + 2,
        "page=%d viewport=%d hbar=%d"
        % (tb.width(), vw, sa.horizontalScrollBar().maximum()))
    chk("no_hscroll_%d" % w_width, sa.horizontalScrollBar().maximum() == 0,
        "max=%d" % sa.horizontalScrollBar().maximum())

    btns = tb._nav_btns
    rows = {}
    right_edges = []
    for b in btns:
        g = b.mapTo(tb, b.rect().topLeft())
        rows.setdefault(g.y(), []).append(g.x())
        right_edges.append(g.x() + b.width())
    chk("three_rows_%d" % w_width, len(rows) == 3,
        "rows=%s" % sorted(len(v) for v in rows.values()))
    counts = sorted(rows.values(), key=lambda xs: min(xs))
    chk("row_split_%d" % w_width, [len(c) for c in counts] == [7, 7, 5],
        "split=%s" % [len(c) for c in counts])
    chk("nav_inside_%d" % w_width, max(right_edges) <= vw,
        "max_right=%d viewport=%d" % (max(right_edges), vw))
    chk("nav_width_clamped_%d" % w_width, tb.nav_strip.width() <= vw,
        "nav=%d viewport=%d" % (tb.nav_strip.width(), vw))
    sa.close()


from core import luck

r = luck.daily("Player", "2026-11-14")
chk("luck_daily", all(k in r for k in ("score", "grade", "yi", "ji")),
    "score=%s grade=%s" % (r.get("score"), r.get("grade")))
chk("luck_stable", luck.daily("Player", "2026-11-14")["score"] == r["score"])

import hashlib


class _NoMd5:
    def __getattr__(self, n):
        return getattr(hashlib, n)

    def new(self, name, *a, **k):
        if name == "md5":
            raise ValueError("md5 disabled")
        return hashlib.new(name, *a, **k)


_orig = luck.hashlib
luck.hashlib = _NoMd5()
try:
    r2 = luck.daily("Player", "2026-11-14")
    chk("luck_no_md5", r2["score"] > 0, "score=%s" % r2["score"])
finally:
    luck.hashlib = _orig


from PySide6.QtGui import QImage, QPixmap
from ui import skins_page

tmp_cape = os.path.join(os.environ.get("TEMP", "."), "_omc_cape_test.png")
cap = QImage(64, 32, QImage.Format_ARGB32)
cap.fill(0)
for y in range(16):
    for x in range(10):
        cap.setPixelColor(x, y, 0xFF6FA8DC)
cap.save(tmp_cape)
pm = skins_page.cape_pixmap(tmp_cape, 3)
chk("cape_pixmap", not pm.isNull(), "%dx%d" % (pm.width(), pm.height()))
icon = skins_page.grid_icon(tmp_cape, 3, cape=True)
chk("cape_icon", not icon.isNull(), "ok")


src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "ui", "music_page.py"), encoding="utf-8").read()
chk("music_no_modal", "没加到本地列表" not in src, "count=%d" % src.count("没加到本地列表"))
chk("music_inline_tip", "没加成：%s" in src)


import struct

ico = open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "assets", "sword.ico"), "rb").read()
n = struct.unpack("<H", ico[4:6])[0]
sizes = []
for i in range(n):
    w = struct.unpack("<BBBBHHII", ico[6 + i * 16:22 + i * 16])[0] or 256
    sizes.append(w)
chk("ico_frames", sizes == [16, 32, 48, 64, 128, 256], str(sizes))
chk("ico_size", 2000 < len(ico) < 6000, "%d B" % len(ico))

print("\nPASS %d  FAIL %d" % (len(PASS), len(FAIL)))
if FAIL:
    print("FAILED: " + ", ".join(FAIL))
