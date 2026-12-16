
import os
import sys


def _lock_path():
    d = os.path.abspath(os.path.expanduser("~/.simple_mc_launcher"))
    try:
        os.makedirs(d, exist_ok=True)
    except Exception:
        return ""
    return os.path.join(d, "omc.launcher.lock")


def _pid_alive(pid):
    if not pid:
        return False
    try:
        if sys.platform.startswith("win"):
            import ctypes

            h = ctypes.windll.kernel32.OpenProcess(0x1000, False, int(pid))
            if not h:
                return False
            try:
                code = ctypes.c_ulong(0)
                ctypes.windll.kernel32.GetExitCodeProcess(
                    h, ctypes.byref(code))
                return code.value == 259
            finally:
                ctypes.windll.kernel32.CloseHandle(h)
        os.kill(int(pid), 0)
        return True
    except Exception:
        return False


def _pid_image(pid):
    if not pid or not sys.platform.startswith("win"):
        return ""
    try:
        import ctypes
        from ctypes import wintypes

        kernel32 = ctypes.windll.kernel32
        h = kernel32.OpenProcess(0x1000, False, int(pid))
        if not h:
            return ""
        try:
            buf = ctypes.create_unicode_buffer(1024)
            size = wintypes.DWORD(1024)
            if kernel32.QueryFullProcessImageNameW(
                    h, 0, buf, ctypes.byref(size)):
                return os.path.basename(buf.value or "").lower()
        finally:
            kernel32.CloseHandle(h)
    except Exception:
        return ""
    return ""






last_reason = ""


def raise_existing(timeout=8.0):
    if not sys.platform.startswith("win"):
        return False
    import time

    deadline = time.time() + max(0.0, float(timeout))
    while True:
        if _raise_once():
            return True
        if time.time() >= deadline:
            return False
        time.sleep(0.25)


def _raise_once():
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32
    found = []
    WNDENUMPROC = ctypes.WINFUNCTYPE(
        wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def _cb(hwnd, _lparam):
        if not user32.IsWindowVisible(hwnd):
            return True
        n = user32.GetWindowTextLengthW(hwnd)
        if n <= 0:
            return True
        buf = ctypes.create_unicode_buffer(n + 1)
        user32.GetWindowTextW(hwnd, buf, n + 1)
        title = buf.value or ""
        if "OMC" not in title and "启动器" not in title:
            return True
        pid = wintypes.DWORD(0)
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        h = kernel32.OpenProcess(0x1000, False, pid.value)
        if not h:
            return True
        try:
            pbuf = ctypes.create_unicode_buffer(1024)
            size = wintypes.DWORD(1024)
            if kernel32.QueryFullProcessImageNameW(h, 0, pbuf, ctypes.byref(size)):
                if os.path.basename(pbuf.value).lower() == "omc.exe":
                    found.append(hwnd)
        finally:
            kernel32.CloseHandle(h)
        return True

    try:
        user32.EnumWindows(WNDENUMPROC(_cb), 0)
    except Exception:
        return False
    if not found:
        return False
    hwnd = found[0]
    try:
        user32.ShowWindow(hwnd, 9)
        user32.SetForegroundWindow(hwnd)
        return True
    except Exception:
        return False


def acquire():
    p = _lock_path()
    if not p:
        return None
    try:
        from PySide6.QtCore import QLockFile

        lock = QLockFile(p)


        lock.setStaleLockTime(0)
        if lock.tryLock(0):
            return lock
        kind = lock.error()
        if kind == QLockFile.LockFailedError:




            try:
                info = lock.getLockInfo()
                pid = int(info[0]) if info else 0
            except Exception:
                pid = 0
            img = _pid_image(pid) if pid else ""
            if pid and _pid_alive(pid) and img in ("omc.exe", ""):
                if raise_existing(timeout=10.0):
                    globals()["last_reason"] = "running"
                    return False


                if sys.platform.startswith("win"):
                    globals()["last_reason"] = "no_window"
                else:
                    globals()["last_reason"] = "running"
                return False

            for attempt in range(2):
                try:
                    lock.removeStaleLockFile()
                    if lock.tryLock(0):
                        return lock
                except Exception:
                    pass
            globals()["last_reason"] = "locked"
            return False
        try:
            lock.removeStaleLockFile()
            if lock.tryLock(0):
                return lock
        except Exception:
            pass
        globals()["last_reason"] = "locked"
        return False
    except Exception:
        return None
