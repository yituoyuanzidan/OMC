
from __future__ import annotations

import hashlib
import re

from concurrent.futures import ThreadPoolExecutor

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QColor, QIcon, QLinearGradient, QPainter, QPixmap
from PySide6.QtWidgets import (
    QButtonGroup, QCheckBox, QComboBox, QHBoxLayout, QLabel, QLineEdit, QListWidget,
    QProgressBar,
    QListWidgetItem, QPushButton, QVBoxLayout, QWidget,
)

APRIL_FOOLS = {
    "2.0", "15w14a", "1.RV-Pre1", "3D Shareware v1.34", "20w14infinite",
    "22w13oneBlockAtATime", "23w13a_or_b", "24w14potato", "25w14craftmine",
}
APRIL_PAT = re.compile(
    r"(oneblockatatime|craftmine|potato|or_b|infinite|shareware|rv-pre|15w14a)", re.I)

GROUP_ALL = "all"
GROUP_RELEASE = "release"
GROUP_SNAPSHOT = "snapshot"
GROUP_APRIL = "april"
GROUP_OLD = "old"
GROUP_LABEL = {GROUP_ALL: "全部", GROUP_RELEASE: "正式版", GROUP_SNAPSHOT: "快照版",
               GROUP_APRIL: "愚人节", GROUP_OLD: "远古版"}


_STAGE = {"snapshot": 1, "pre": 2, "rc": 3}


def classify(ver: dict) -> str:
    vid = str(ver.get("id") or "")
    vtype = ver.get("type") or ""
    if vtype in ("old_beta", "old_alpha"):
        return GROUP_OLD
    if vid in APRIL_FOOLS or APRIL_PAT.search(vid):
        return GROUP_APRIL
    if vtype == "snapshot":
        return GROUP_SNAPSHOT
    return GROUP_RELEASE


def version_key(vid: str):
    s = str(vid or "").lower()
    m = re.match(r"^(\d+)\.(\d+)(?:\.(\d+))?", s)
    if m:
        a, b = int(m.group(1)), int(m.group(2))
        c = int(m.group(3) or 0)
        rest = s[m.end():]
        st = 0
        for name, rank in _STAGE.items():
            if name in rest:
                st = rank
                break
        if st == 0:
            st = 4
        n = 0
        mm = re.search(r"(?:snapshot|pre|rc)[-_ ]?(\d+)", rest)
        if mm:
            n = int(mm.group(1))
        return (3, a, b, c, st, n, s)
    m = re.match(r"^(\d{2})w(\d{2})", s)
    if m:
        return (2, int(m.group(1)), int(m.group(2)), 0, 0, 0, s)
    m = re.match(r"^([ab])(\d+)\.(\d+)(?:\.(\d+))?", s)
    if m:
        return (1, int(m.group(2)), int(m.group(3)), int(m.group(4) or 0), 0, 0, s)
    return (0, 0, 0, 0, 0, 0, s)


_COVER_CACHE: dict[str, QIcon] = {}


def cover_icon(vid: str, size: int = 52) -> QIcon:
    if vid in _COVER_CACHE:
        return _COVER_CACHE[vid]
    h = int(hashlib.md5(vid.encode("utf-8")).hexdigest()[:8], 16)
    hue = h % 360
    top = QColor.fromHsv(hue, 130, 245)
    bottom = QColor.fromHsv((hue + 32) % 360, 170, 170)
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing, True)
    grad = QLinearGradient(0, 0, size, size)
    grad.setColorAt(0.0, top)
    grad.setColorAt(1.0, bottom)
    p.setBrush(grad)
    p.setPen(Qt.NoPen)
    p.drawRoundedRect(0, 0, size, size, 8, 8)

    p.setPen(QColor(255, 255, 255, 230))
    f = p.font()
    f.setBold(True)
    f.setPixelSize(int(size * 0.42))
    p.setFont(f)
    head = vid.replace("-", "").replace(" ", "")[:2]
    p.drawText(pm.rect(), Qt.AlignCenter, head)
    p.end()
    icon = QIcon(pm)
    _COVER_CACHE[vid] = icon
    return icon


def _official_icon(path: str, size: int = 52):
    pm = QPixmap(path)
    if pm.isNull():
        return None
    w, h = pm.width(), pm.height()
    edge = min(w, h)
    pm = pm.copy((w - edge) // 2, (h - edge) // 2, edge, edge)
    return QIcon(pm.scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation))


class VersionDownloadPage(QWidget):
    def __init__(self, host, parent=None):
        super().__init__(parent)
        self.host = host
        self.group = GROUP_ALL
        self._rows: list[dict] = []
        self._auto_timer = QTimer(self)
        self._auto_timer.setSingleShot(True)
        self._auto_timer.timeout.connect(self._auto_install)
        self._pending = ""
        self._cover_tried = set()
        self._cover_pool = None
        self._build()
        self._await_catalog()


    def _build(self):
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(10)

        tip = QLabel(
            "全部官方版本，按版本号从新到旧排列；每条都有封面。"
            "点一条就会自动开始安装（可在右下角关掉），装完回版本列表即可启动。")
        tip.setObjectName("FieldLabel")
        tip.setWordWrap(True)
        v.addWidget(tip)

        bar = QHBoxLayout()
        bar.setSpacing(8)
        self.btn_group = QButtonGroup(self)
        self.btn_group.setExclusive(True)
        for g in (GROUP_ALL, GROUP_RELEASE, GROUP_SNAPSHOT, GROUP_APRIL, GROUP_OLD):
            b = QPushButton(GROUP_LABEL[g])
            b.setCheckable(True)
            b.setObjectName("TypeFilter")
            b.setProperty("kind", g)
            b.clicked.connect(lambda _c=False, gg=g: self.set_group(gg))
            self.btn_group.addButton(b)
            bar.addWidget(b)
            if g == GROUP_ALL:
                b.setChecked(True)

        self.edit_search = QLineEdit()
        self.edit_search.setPlaceholderText("搜版本号，如 1.21 / 23w / 1.7.10")
        self.edit_search.textChanged.connect(lambda _t: self.refresh())
        bar.addWidget(self.edit_search, 1)
        v.addLayout(bar)

        self.list = QListWidget()
        self.list.setUniformItemSizes(True)
        self.list.setIconSize(QSize(44, 44))
        self.list.itemClicked.connect(self._on_clicked)

        self.list.verticalScrollBar().valueChanged.connect(self._load_more_covers)
        self.list.itemDoubleClicked.connect(lambda _it: self._install())
        v.addWidget(self.list, 1)

        bottom = QHBoxLayout()
        self.lab_count = QLabel("")
        self.lab_count.setObjectName("FieldLabel")
        bottom.addWidget(self.lab_count)
        bottom.addStretch(1)

        self.combo_loader = QComboBox()
        self.combo_loader.addItem("无（纯净版）", "")
        for label, key in (("Fabric", "fabric"), ("Forge", "forge"),
                           ("NeoForge", "neoforge"), ("Quilt", "quilt")):
            self.combo_loader.addItem(label, key)
        self.combo_loader.setToolTip("装完原版后自动套上这个模组加载器")
        bottom.addWidget(self.combo_loader)

        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.setValue(0)
        self.bar.setFormat("%p%")
        self.bar.setFixedWidth(140)
        self.bar.setVisible(False)
        bottom.addWidget(self.bar)

        self.chk_auto = QCheckBox("选中即安装（默认关）")
        self.chk_auto.setChecked(False)
        self.chk_auto.setToolTip("点一条版本就自动开始下载安装；取消勾选后需点右侧按钮")
        bottom.addWidget(self.chk_auto)

        self.lab_state = QLabel("")
        self.lab_state.setObjectName("FieldLabel")
        bottom.addWidget(self.lab_state)

        self.btn_install = QPushButton("安装所选")
        self.btn_install.setObjectName("PrimaryButton")
        self.btn_install.clicked.connect(self._install)
        self.btn_install.setEnabled(False)
        bottom.addWidget(self.btn_install)
        v.addLayout(bottom)


    def _await_catalog(self):
        self._tries = 0
        self._poll()

    def _poll(self):
        data = getattr(self.host, "version_data", None) or []
        if data:
            self._rows = list(data)
            self.refresh()
            return
        self._tries += 1
        if self._tries > 40:
            self.lab_state.setText("版本清单还没取到，检查网络或在「启动游戏」页刷新一下")
            return
        self.lab_state.setText("正在获取版本清单…")
        QTimer.singleShot(500, self._poll)

    def set_group(self, group: str):
        self.group = group
        self.refresh()

    def refresh(self):
        keyword = self.edit_search.text().strip().lower()
        try:
            local = set(self.host._all_local_versions())
        except Exception:
            local = set()

        items = [r for r in self._rows if r.get("id")]
        if self.group != GROUP_ALL:
            items = [r for r in items if classify(r) == self.group]
        if keyword:
            items = [r for r in items if keyword in str(r.get("id", "")).lower()]

        items.sort(key=lambda r: version_key(str(r.get("id"))), reverse=True)

        self.list.setUpdatesEnabled(False)
        self.list.clear()
        for r in items:
            vid = str(r.get("id"))
            kind = classify(r)
            tail = "   已安装" if vid in local else ""
            item = QListWidgetItem(cover_icon(vid),
                                   "%s    %s%s" % (vid, GROUP_LABEL[kind], tail))
            item.setData(Qt.UserRole, vid)
            item.setToolTip("版本：%s\n类型：%s\n发布时间：%s\n点击即安装"
                            % (vid, GROUP_LABEL[kind],
                               (r.get("releaseTime") or r.get("time") or "")[:10]))
            self.list.addItem(item)
        self.list.setUpdatesEnabled(True)

        self.lab_count.setText("共 %d 个（%s）" % (len(items), GROUP_LABEL[self.group]))
        self.lab_state.setText("")
        self._sync_install_state()
        self._cover_rows = items
        self._load_official_covers(items[:120])


    def _load_more_covers(self, value=None):
        try:
            sb = self.list.verticalScrollBar()
            if sb.maximum() - sb.value() > 400:
                return
            rows = getattr(self, "_cover_rows", None)
            if not rows:
                return
            done = len(getattr(self, "_cover_tried", ()))
            if done >= len(rows):
                return
            self._load_official_covers(rows[done:done + 120])
        except Exception:
            pass


    def _load_official_covers(self, rows):
        try:
            from core import versionart
        except Exception:
            return
        todo = []
        for r in rows:
            vid = str(r.get("id") or "")
            if not vid or vid in self._cover_tried:
                continue
            self._cover_tried.add(vid)
            todo.append(vid)
        if not todo:
            return

        if self._cover_pool is None:
            self._cover_pool = ThreadPoolExecutor(max_workers=4,
                                                  thread_name_prefix="omc-cover")

        def work(vid):
            try:
                return vid, versionart.get(vid)
            except Exception:
                return vid, ""

        for fut in [self._cover_pool.submit(work, v) for v in todo]:
            fut.add_done_callback(self._on_cover_done)

    def _on_cover_done(self, fut):
        try:
            vid, path = fut.result()
        except Exception:
            return
        if not path:
            return
        icon = _official_icon(path)
        if icon is None:
            return
        QTimer.singleShot(0, lambda: self._apply_icon(vid, icon))

    def _apply_icon(self, vid, icon):
        for i in range(self.list.count()):
            it = self.list.item(i)
            if it.data(Qt.UserRole) == vid:
                it.setIcon(icon)
                it.setToolTip(it.toolTip().split("\n点击即安装")[0] +
                              "\n封面：Mojang 官方宣传图\n点击即安装")
                break


    def _current_id(self) -> str:
        it = self.list.currentItem()
        return it.data(Qt.UserRole) if it else ""

    def _sync_install_state(self):
        vid = self._current_id()
        installed = False
        if vid:
            try:
                installed = vid in set(self.host._all_local_versions())
            except Exception:
                installed = False
        self.btn_install.setEnabled(bool(vid))
        self.btn_install.setText("已安装，重新安装" if installed else "安装所选")

    def _on_clicked(self, item):
        vid = item.data(Qt.UserRole) if item else ""
        if not vid or not self.chk_auto.isChecked():
            return
        try:
            if vid in set(self.host._all_local_versions()):
                return
        except Exception:
            pass
        self._pending = vid
        self._auto_timer.start(1200)

    def _auto_install(self):
        if not self._pending:
            return
        vid, self._pending = self._pending, ""
        if self._current_id() != vid:
            return
        self._install()

    def _install(self):

        if self._is_downloading():
            self._cancel_install()
            return
        vid = self._current_id()
        if not vid:
            return
        loader = self.combo_loader.currentData() if hasattr(self, "combo_loader") else ""
        try:
            self.host._start_install(vid)
            self.lab_state.setText("已开始安装 %s%s" % (
                vid, "（装完套 " + self.combo_loader.currentText() + "）" if loader else ""))
            self._mirror_progress()
        except Exception as e:
            self.lab_state.setText("安装失败：%s" % e)
        if loader:
            self._apply_loader_after(vid, loader)

    def _is_downloading(self) -> bool:
        try:
            src = getattr(self.host, "progress", None)
            if src is not None and src.isVisible():
                return True
            w = getattr(self.host, "install_worker", None)
            return bool(w is not None and w.isRunning())
        except Exception:
            return False

    def _cancel_install(self):
        try:
            w = getattr(self.host, "install_worker", None)
            if w is not None and w.isRunning():
                w.cancel()
            self.lab_state.setText("已取消下载")
            self.bar.setVisible(False)
            self.btn_install.setText("安装所选")
            self._clean_partial()
        except Exception as e:
            self.lab_state.setText("取消失败：%s" % e)

    def _clean_partial(self):
        vid = self._current_id()
        if vid:
            self.lab_state.setText("已取消下载（未安装的文件请手动在版本目录删除）")


    def _mirror_progress(self):
        try:
            src = getattr(self.host, "progress", None)
            if src is None:
                return
            downloading = bool(src.isVisible())
            self.bar.setVisible(downloading)
            try:
                self.btn_install.setText("取消下载" if downloading else "安装所选")
            except Exception:
                pass
            self.bar.setValue(int(src.value()))
            if src.isVisible():
                QTimer.singleShot(250, self._mirror_progress)
            else:
                self.bar.setVisible(False)
        except Exception:
            pass

    def _apply_loader_after(self, vid, loader):
        try:
            from core import loaders
        except Exception:
            return
        self.lab_state.setText("原版装完会自动装 %s…" % loader)

        def work():
            import time
            for _ in range(600):
                time.sleep(0.5)
                try:
                    st = getattr(self.host, "progress", None)
                    if st is not None and not st.isVisible():
                        break
                except Exception:
                    break
            fn = getattr(loaders, "install", None) or getattr(loaders, "install_loader", None)
            if fn is None:
                QTimer.singleShot(0, lambda: self.lab_state.setText(
                    "本版没有自动装加载器的入口，请在「模组与资源 → 已装模组」里手动选"))
                return
            try:
                fn(vid, loader)
                QTimer.singleShot(0, lambda: self.lab_state.setText("%s 已套上 %s" % (vid, loader)))
            except Exception as e:
                QTimer.singleShot(0, lambda: self.lab_state.setText("装加载器失败：%s" % e))

        import threading
        threading.Thread(target=work, daemon=True).start()
