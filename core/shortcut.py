
import json
import os
import shutil
import subprocess
import sys
import tempfile

from . import platform_utils



SHORTCUT_NAME = "OMC 启动器"



LEGACY_NAMES = ("OMC启动器", "我的世界启动器")


APP_EXE_NAMES = ("omc.exe", "omc-win7.exe", "simplemc.exe")


CSIDL_DESKTOPDIRECTORY = 0x0010
CSIDL_PROGRAMS = 0x0002


def _shell_folder(csidl):
    if not platform_utils.WINDOWS:
        return ""
    import ctypes
    buf = ctypes.create_unicode_buffer(260)
    try:
        if ctypes.windll.shell32.SHGetFolderPathW(None, csidl, None, 0, buf) == 0:
            return buf.value
    except Exception:
        pass
    return ""


def desktop_dir():
    if platform_utils.WINDOWS:
        p = _shell_folder(CSIDL_DESKTOPDIRECTORY)
        if p:
            return p
        return os.path.join(os.path.expanduser("~"), "Desktop")

    xdg = os.environ.get("XDG_DESKTOP_DIR")
    if xdg and os.path.isdir(os.path.expanduser(xdg)):
        return os.path.expanduser(xdg)
    for name in ("Desktop", "桌面"):
        p = os.path.join(os.path.expanduser("~"), name)
        if os.path.isdir(p):
            return p
    return os.path.join(os.path.expanduser("~"), "Desktop")


def start_menu_dir():
    if not platform_utils.WINDOWS:
        return ""
    p = _shell_folder(CSIDL_PROGRAMS)
    if p:
        return p
    appdata = os.environ.get("APPDATA") or os.path.join(
        os.path.expanduser("~"), "AppData", "Roaming")
    return os.path.join(appdata, "Microsoft", "Windows", "Start Menu", "Programs")


def shortcut_path(name=SHORTCUT_NAME):
    if platform_utils.LINUX:
        return os.path.join(desktop_dir(), name + ".desktop")
    return os.path.join(desktop_dir(), name + ".lnk")


def current_target():
    if getattr(sys, "frozen", False):
        exe = sys.executable
        return exe, "", os.path.dirname(exe), exe
    exe = sys.executable
    w = exe
    for cand in ("pythonw.exe", "pythonw"):
        p = os.path.join(os.path.dirname(exe), cand)
        if os.path.exists(p):
            w = p
            break
    try:
        root = os.path.dirname(os.path.abspath(sys.argv[0]))
    except Exception:
        root = os.path.dirname(os.path.abspath(__file__))
        root = os.path.dirname(root)
    main_py = os.path.join(root, "main.py")
    icon = os.path.join(root, "assets", "sword.ico")
    if not os.path.exists(icon):
        icon = os.path.join(root, "assets", "sword_preview.png")
    return w, '"%s"' % main_py, root, icon


def _ps_quote(text):
    return str(text).replace("`", "``").replace('"', '`"')


def _shell_exe():
    candidates = [
        r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe",
        r"C:\Windows\SysWOW64\WindowsPowerShell\v1.0\powershell.exe",
    ]
    for p in candidates:
        if os.path.exists(p):
            return p
    for name in ("powershell", "pwsh"):
        p = shutil.which(name)
        if p:
            return p
    return None


def _run_ps(script, timeout=40):
    shell = _shell_exe()
    if not shell:
        return False
    fd, path = tempfile.mkstemp(suffix=".ps1")
    os.close(fd)
    try:
        with open(path, "w", encoding="utf-8-sig") as f:
            f.write(script)
        subprocess.run(
            [shell, "-NoProfile", "-NonInteractive",
             "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden", "-File", path],
            capture_output=True, timeout=timeout,
            creationflags=platform_utils.no_window_flags(),
        )
        return True
    except Exception:
        return False
    finally:
        try:
            os.remove(path)
        except OSError:
            pass


def link_info(lnk):
    if not platform_utils.WINDOWS or not os.path.exists(lnk):
        return None
    fd, out = tempfile.mkstemp(suffix=".txt")
    os.close(fd)
    body = (
        '$ErrorActionPreference = "SilentlyContinue"\n'
        '$sh = New-Object -ComObject WScript.Shell\n'
        '$s = $sh.CreateShortcut("%s")\n'
        '$lines = @($s.TargetPath, $s.Arguments, $s.WorkingDirectory, $s.IconLocation)\n'
        '[IO.File]::WriteAllLines("%s", $lines, [Text.Encoding]::UTF8)\n'
    ) % (_ps_quote(lnk), _ps_quote(out))
    rows = []
    try:
        if _run_ps(body, timeout=30):
            with open(out, "r", encoding="utf-8-sig", errors="replace") as f:
                rows = f.read().splitlines()
    except Exception:
        rows = []
    finally:
        try:
            os.remove(out)
        except OSError:
            pass
    while len(rows) < 4:
        rows.append("")
    return {
        "target": (rows[0] or "").strip(),
        "args": (rows[1] or "").strip(),
        "workdir": (rows[2] or "").strip(),
        "icon": (rows[3] or "").strip(),
    }


def link_healthy(lnk, expected=None):
    if not os.path.exists(lnk):
        return False, "文件不存在"
    info = link_info(lnk)
    if not info:
        return False, "读不出来"
    target = info["target"]
    if not target:
        return False, "没有目标路径"
    if not os.path.exists(target):
        return False, "指向的文件已不存在：%s" % target
    if expected:
        try:
            if os.path.normcase(os.path.abspath(target)) != \
                    os.path.normcase(os.path.abspath(expected)):
                return False, "指向别的程序：%s" % target
        except Exception:
            pass
    return True, ""










_CACHE_NAME = "shortcut_state.json"


def _cache_file():
    base = os.path.join(os.path.expanduser("~"), ".simple_mc_launcher")
    try:
        os.makedirs(base, exist_ok=True)
    except Exception:
        pass
    return os.path.join(base, _CACHE_NAME)


def _log(msg):
    try:
        import time

        path = os.path.join(os.path.expanduser("~"), ".simple_mc_launcher",
                            "shortcut.log")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "a", encoding="utf-8") as f:
            f.write("[%s] %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg))
    except Exception:
        pass


def _stamp(path):
    try:
        return int(os.stat(path).st_mtime)
    except OSError:
        return 0


def _cache_read():
    try:
        with open(_cache_file(), "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _cache_write(data):
    try:
        with open(_cache_file(), "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
    except Exception:
        pass


def _cache_trusts(lnk, expected):
    cache = _cache_read()
    exe = cache.get("exe") or ""
    stamps = cache.get("stamps") or {}
    if expected and os.path.normcase(exe) != os.path.normcase(expected):
        return False
    stamp = _stamp(lnk)
    return bool(stamp) and stamps.get(lnk) == stamp


def _legacy_unchanged(name):
    cache = _cache_read()
    seen = cache.get("legacy") or {}
    for folder in (desktop_dir(), start_menu_dir()):
        if not folder:
            continue
        for old in LEGACY_NAMES:
            if old == name:
                continue
            p = os.path.join(folder, old + ".lnk")
            stamp = _stamp(p)
            if stamp:
                if seen.get(p) != stamp:
                    return False
            elif p in seen:
                return False
    return True


def _remember(name, target, desktop, menu):
    stamps = {}
    legacy = {}
    for p in (desktop, menu):
        if p:
            stamp = _stamp(p)
            if stamp:
                stamps[p] = stamp
    for folder in (desktop_dir(), start_menu_dir()):
        if not folder:
            continue
        for old in LEGACY_NAMES:
            if old == name:
                continue
            p = os.path.join(folder, old + ".lnk")
            stamp = _stamp(p)
            if stamp:
                legacy[p] = stamp
    _cache_write({"exe": target or "", "stamps": stamps, "legacy": legacy})


def shortcut_state(name=SHORTCUT_NAME, deep=False):
    p = shortcut_path(name)
    exists = os.path.exists(p)
    healthy = False
    why = "文件不存在"
    pending = False
    if exists:
        expected = None
        if getattr(sys, "frozen", False):
            expected = sys.executable


        if _cache_trusts(p, expected):
            healthy, why = True, ""
        elif deep:
            healthy, why = link_healthy(p, expected)
        else:
            healthy, why = True, ""
            pending = True
    return {
        "path": p,
        "exists": exists,
        "healthy": healthy,
        "why": why,
        "pending": pending,
        "supported": bool(platform_utils.WINDOWS or platform_utils.LINUX),
    }


def create_shortcut(target, working_dir, lnk, icon=None, description="OMC 启动器",
                    args=""):
    if not platform_utils.WINDOWS:
        if platform_utils.LINUX:
            return _create_desktop_entry(target, working_dir, lnk, icon, description,
                                         args)
        return False

    icon = icon or target
    shell = _shell_exe()
    if not shell:
        return False
    script = (
        '$ErrorActionPreference = "Stop"\n'
        '$sh = New-Object -ComObject WScript.Shell\n'
        '$s = $sh.CreateShortcut("%s")\n'
        '$s.TargetPath = "%s"\n'
        '$s.Arguments = "%s"\n'
        '$s.WorkingDirectory = "%s"\n'
        '$s.IconLocation = "%s,0"\n'
        '$s.Description = "%s"\n'
        '$s.Save()\n'
    ) % tuple(_ps_quote(v) for v in (lnk, target, args, working_dir, icon, description))

    fd, path = tempfile.mkstemp(suffix=".ps1")
    os.close(fd)
    with open(path, "w", encoding="utf-8-sig") as f:
        f.write(script)
    try:
        subprocess.run(
            [shell, "-NoProfile", "-NonInteractive",
             "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden", "-File", path],
            capture_output=True, timeout=40,
            creationflags=platform_utils.no_window_flags(),
        )
    finally:
        try:
            os.remove(path)
        except OSError:
            pass
    return os.path.exists(lnk)


def _desktop_entry_text(target, working_dir, icon, description, args=""):

    exec_line = '"%s"' % target
    if args:
        exec_line += " " + args
    return (
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Version=1.0\n"
        "Name=%s\n"
        "Exec=%s\n"
        "Path=%s\n"
        "Icon=%s\n"
        "Terminal=false\n"
        "Categories=Game;\n"
        "Comment=%s\n"
    ) % (description, exec_line, working_dir, icon or target, description)


def _create_desktop_entry(target, working_dir, path, icon, description, args=""):
    text = _desktop_entry_text(target, working_dir, icon, description, args)
    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        os.chmod(path, 0o755)

        apps = os.path.join(os.path.expanduser("~"), ".local", "share", "applications")
        os.makedirs(apps, exist_ok=True)
        with open(os.path.join(apps, os.path.basename(path)), "w",
                  encoding="utf-8") as f:
            f.write(text)
        return os.path.exists(path)
    except Exception:
        return False


def ensure_desktop_shortcut(name=SHORTCUT_NAME, force=False, allow_source=False,
                            repair=True):
    if not getattr(sys, "frozen", False) and not allow_source:
        return None
    target, args, workdir, icon = current_target()
    lnk = shortcut_path(name)
    if os.path.exists(lnk) and not force:
        if not repair:
            return lnk
        ok, _why = link_healthy(lnk, target)
        if ok:
            return lnk
        force = True
    if platform_utils.MACOS:
        return None
    try:
        ok = create_shortcut(target, workdir, lnk, icon=icon, args=args)
        return lnk if ok else None
    except Exception:
        return None


def ensure_start_menu_shortcut(name=SHORTCUT_NAME, force=False, repair=True):
    if not platform_utils.WINDOWS or not getattr(sys, "frozen", False):
        return None
    folder = start_menu_dir()
    if not folder:
        return None
    lnk = os.path.join(folder, name + ".lnk")
    target, args, workdir, icon = current_target()
    try:
        os.makedirs(folder, exist_ok=True)
    except Exception:
        return None
    if os.path.exists(lnk) and not force:
        if not repair:
            return lnk
        ok, _why = link_healthy(lnk, target)
        if ok:
            return lnk
    try:
        ok = create_shortcut(target, workdir, lnk, icon=icon, args=args)
        return lnk if ok else None
    except Exception:
        return None


def _looks_like_ours(target):
    if not target:
        return True
    if os.path.exists(target):
        return os.path.basename(target).lower() in APP_EXE_NAMES

    return os.path.basename(target).lower() in APP_EXE_NAMES


def _cleanup_legacy(name=SHORTCUT_NAME, folders=None):
    removed = []
    if not platform_utils.WINDOWS:
        return removed
    if folders is None:
        folders = [desktop_dir(), start_menu_dir()]
    for folder in folders:
        if not folder or not os.path.isdir(folder):
            continue
        for old in LEGACY_NAMES:
            if old == name:
                continue
            p = os.path.join(folder, old + ".lnk")
            if not os.path.exists(p):
                continue
            info = link_info(p)
            target = (info or {}).get("target", "")
            if target and os.path.exists(target):
                continue
            if not _looks_like_ours(target):
                continue
            try:
                os.remove(p)
                removed.append(p)
            except OSError:
                pass
    return removed


def repair_shortcuts(name=SHORTCUT_NAME):
    result = {"desktop": None, "start": None, "removed": [], "fast": False}
    if platform_utils.MACOS:
        _log("跳过核对：macOS")
        return result
    if not getattr(sys, "frozen", False):
        _log("跳过核对：源码运行")
        return result
    try:
        target, _args, _workdir, _icon = current_target()
        desk = shortcut_path(name)
        folder = start_menu_dir()
        menu = os.path.join(folder, name + ".lnk") if folder else None
        if (os.path.exists(desk) and _cache_trusts(desk, target)
                and (not menu or _cache_trusts(menu, target))
                and _legacy_unchanged(name)):
            result.update(desktop=desk, start=menu, fast=True)
            _log("快照命中，跳过核对（0 个外部进程）")
            return result
        result["desktop"] = ensure_desktop_shortcut(name)
        result["start"] = ensure_start_menu_shortcut(name)
        result["removed"] = _cleanup_legacy(name)
        _remember(name, target, result["desktop"] or desk, result["start"] or menu)
        _log("完整核对：桌面=%s 开始菜单=%s 清理=%s"
             % (result["desktop"], result["start"], result["removed"]))
    except Exception as e:
        import traceback

        _log("核对出错：%r\n%s" % (e, traceback.format_exc()))
    return result
