
import os
import queue
import threading

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtWidgets import (QApplication, QFrame, QHBoxLayout, QLabel,
                               QPushButton, QVBoxLayout)

MARGIN = 12
GAP = 8
MAX_TOASTS = 4

_WAV_CANDIDATES = [
    r"C:\Windows\Media\Windows Ding.wav",
    r"C:\Windows\Media\Windows Notify System Generic.wav",
    r"C:\Windows\Media\Windows Notify.wav",
    r"C:\Windows\Media\ding.wav",
    r"C:\Windows\Media\notify.wav",
]

_sound_q = queue.Queue()
_sound_thread = None


def _sound_worker():
    while True:
        path = _sound_q.get()
        try:
            if path and os.path.isfile(path):
                import winsound
                winsound.PlaySound(path, winsound.SND_FILENAME)
            else:
                import winsound
                winsound.MessageBeep(winsound.MB_ICONASTERISK)
        except Exception:
            pass
        finally:
            _sound_q.task_done()


def ding():
    global _sound_thread
    if _sound_thread is None:
        _sound_thread = threading.Thread(target=_sound_worker, daemon=True,
                                         name="omc-ding")
        _sound_thread.start()
    path = ""
    for p in _WAV_CANDIDATES:
        if os.path.isfile(p):
            path = p
            break
    try:
        _sound_q.put_nowait(path)
    except Exception:
        pass


def play_any(path):
    if not path:
        ding()
        return
    ext = os.path.splitext(path)[1].lower()
    if ext == ".wav" and os.path.isfile(path):
        global _sound_thread
        if _sound_thread is None:
            _sound_thread = threading.Thread(target=_sound_worker, daemon=True,
                                             name="omc-ding")
            _sound_thread.start()
        _sound_q.put_nowait(path)
    else:
        ToastCenter.player_once(path)


class Toast(QFrame):
    clicked = Signal(str, object)

    def __init__(self, kind, title, body, key, parent=None):
        super().__init__(parent, Qt.Window | Qt.FramelessWindowHint |
                         Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus)
        self.kind = kind
        self.key = key
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setFixedWidth(330)
        self.setStyleSheet(
            "QFrame#Toast{background:#22262F;border:1px solid #3A4150;"
            "border-radius:10px;}"
            "QLabel#toastTitle{color:#FFFFFF;font-size:13px;font-weight:700;}"
            "QLabel#toastBody{color:#C6CEDB;font-size:12px;}"
            "QPushButton#toastClose{color:#98A2B3;border:none;font-size:14px;}")
        self.setObjectName("Toast")

        v = QVBoxLayout(self)
        v.setContentsMargins(12, 10, 10, 10)
        v.setSpacing(4)
        head = QHBoxLayout()
        self.lb_title = QLabel(title)
        self.lb_title.setObjectName("toastTitle")
        head.addWidget(self.lb_title, 1)
        self.btn_x = QPushButton("×")
        self.btn_x.setObjectName("toastClose")
        self.btn_x.setFixedSize(22, 22)
        self.btn_x.clicked.connect(self.close)
        head.addWidget(self.btn_x)
        v.addLayout(head)
        self.lb_body = QLabel(body)
        self.lb_body.setObjectName("toastBody")
        self.lb_body.setWordWrap(True)
        v.addWidget(self.lb_body)
        self.adjustSize()

    def mouseReleaseEvent(self, e):
        try:
            self.clicked.emit(self.kind, self.key)
        except Exception:
            pass
        self.close()
        super().mouseReleaseEvent(e)


class ToastCenter(QObject):
    _inst = None
    open_chat = Signal(str, object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.items = []
        self._one = None
        self.open_chat.connect(self._dispatch)

    @classmethod
    def get(cls):
        if cls._inst is None:
            cls._inst = ToastCenter()
        return cls._inst


    @classmethod
    def player_once(cls, path):
        try:
            from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput
            from PySide6.QtCore import QUrl
            if getattr(cls, "_pl", None) is None:
                cls._pl = QMediaPlayer()
                cls._out = QAudioOutput()
                cls._pl.setAudioOutput(cls._out)
            cls._pl.setSource(QUrl.fromLocalFile(path))
            cls._pl.play()
        except Exception:
            ding()

    def _dispatch(self, kind, key):
        target = getattr(self, "host", None)
        if target is None:
            return
        try:
            if kind == "friend":
                target._open_chat_by_name(key)
            elif kind == "group":
                target._open_group_by_id(key)
        except Exception:
            pass


    def show_toast(self, title, body, kind="friend", key=None, life=4200):
        if QApplication.instance() is None:
            return
        t = Toast(kind, title, body, key)
        t.clicked.connect(self._on_clicked)
        self.items.append(t)
        while len(self.items) > MAX_TOASTS:
            old = self.items.pop(0)
            try:
                old.close()
            except Exception:
                pass
        t.show()
        self._reflow()
        QTimer.singleShot(life, lambda: self._expire(t))
        return t

    def _on_clicked(self, kind, key):
        self.open_chat.emit(kind, key)

    def _expire(self, t):
        if t in self.items:
            self.items.remove(t)
        try:
            t.close()
        except Exception:
            pass
        self._reflow()

    def _reflow(self):
        screen = QApplication.primaryScreen()
        if screen is None:
            return
        geo = screen.availableGeometry()
        bottom = geo.bottom() - MARGIN
        for t in reversed(self.items):
            t.adjustSize()
            h = t.height()
            y = bottom - h
            t.setGeometry(geo.right() - MARGIN - t.width(), y,
                          t.width(), h)
            bottom = y - GAP


def notify(host, title, body, kind="friend", key=None, sound=True):
    center = ToastCenter.get()
    center.host = host
    if sound:
        ding()
    center.show_toast(title, body, kind, key)
