
from __future__ import annotations

import os
import sys
import threading
import time
import traceback

_enabled = False
_beat = time.time()
_thread = None
_threshold = 2.0
_log_path = ""
_last_report = 0.0


def _path() -> str:
    global _log_path
    if _log_path:
        return _log_path
    try:
        d = os.path.join(os.path.expanduser("~"), ".simple_mc_launcher")
    except Exception:
        d = "."
    try:
        os.makedirs(d, exist_ok=True)
    except Exception:
        pass
    _log_path = os.path.join(d, "hang.log")
    return _log_path


def beat():
    global _beat
    _beat = time.time()


def _fmt_frames(frames) -> str:
    out = []
    for tid, frame in frames.items():
        if tid != threading.main_thread().ident:
            continue
        stack = traceback.format_stack(frame)
        out.append("".join(stack[-12:]))
    return "\n".join(out) or "(取不到主线程栈)"


def _loop():
    global _last_report
    while True:
        time.sleep(0.5)
        gap = time.time() - _beat
        if gap < _threshold:
            continue
        if time.time() - _last_report < 3.0:
            continue
        _last_report = time.time()
        try:
            frames = sys._current_frames()
            text = _fmt_frames(frames)
        except Exception as e:
            text = "(抓栈失败: %s)" % e
        try:
            with open(_path(), "a", encoding="utf-8") as f:
                f.write("\n" + "=" * 70 + "\n")
                f.write("卡死 %.1f 秒 @ %s\n" % (gap, time.strftime("%Y-%m-%d %H:%M:%S")))
                f.write(text + "\n")
        except Exception:
            pass


def start(threshold: float = 2.0) -> bool:
    global _enabled, _thread, _threshold
    if _enabled:
        return True
    _threshold = threshold
    _enabled = True
    beat()
    _thread = threading.Thread(target=_loop, name="omc-watchdog", daemon=True)
    _thread.start()
    return True


def attach(qt_app, interval_ms: int = 200, threshold: float = None):
    try:
        from PySide6.QtCore import QTimer
    except Exception:
        return start()
    t = QTimer(qt_app)
    t.timeout.connect(beat)
    t.start(interval_ms)
    qt_app._omc_watchdog_timer = t
    thr = threshold
    if thr is None:
        try:
            thr = float(os.environ.get("OMC_HANG_SEC") or 2.0)
        except Exception:
            thr = 2.0
    return start(thr)
