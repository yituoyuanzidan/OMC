
import os
import shutil
import sys

AUMID = "OMC.Launcher.App.1"


def _data_dir():
    d = os.path.abspath(os.path.expanduser("~/.simple_mc_launcher"))
    try:
        os.makedirs(d, exist_ok=True)
    except Exception:
        return ""
    return d


def stable_icon(ico_path=""):
    d = _data_dir()
    if not d or not ico_path or not os.path.isfile(ico_path):
        return ""
    dst = os.path.abspath(os.path.join(d, "taskbar.ico"))
    try:

        if (not os.path.isfile(dst)
                or os.path.getsize(dst) != os.path.getsize(ico_path)):
            shutil.copyfile(ico_path, dst)
        return dst if os.path.isfile(dst) else ""
    except Exception:
        return ""


def icon_uri(ico_path=""):
    uri = stable_icon(ico_path)
    if uri:
        return uri
    if getattr(sys, "frozen", False):
        exe = os.path.abspath(sys.executable)
        if exe.lower().endswith(".exe") and os.path.isfile(exe):
            return exe
    if ico_path and os.path.isfile(ico_path):
        return os.path.abspath(ico_path)
    return ""


def register(ico_path="", name="OMC 启动器"):
    import winreg

    uri = icon_uri(ico_path)
    key_path = r"Software\Classes\AppUserModelId\%s" % AUMID
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key_path) as k:
        winreg.SetValueEx(k, "DisplayName", 0, winreg.REG_SZ, name)
        if uri:
            winreg.SetValueEx(k, "IconUri", 0, winreg.REG_SZ, uri)
    return uri


def _notify_shell():
    try:
        import ctypes

        SHCNE_ASSOCCHANGED = 0x08000000
        SHCNF_IDLIST = 0x0000
        ctypes.windll.shell32.SHChangeNotify(
            SHCNE_ASSOCCHANGED, SHCNF_IDLIST, None, None)
    except Exception:
        pass


def apply(ico_path="", name="OMC 启动器"):
    if not sys.platform.startswith("win"):
        return False
    try:
        uri = register(ico_path, name)
    except Exception:
        return False
    try:
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(AUMID)
    except Exception:
        return False
    if uri and uri.lower().endswith(".ico"):

        _notify_shell()
    return True
