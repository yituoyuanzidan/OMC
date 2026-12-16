

import os
import subprocess
import sys

DISPLAY = "网易版《我的世界》"
SITE = "https://mc.163.com/"


_COMMON = [
    r"C:\Program Files (x86)\Netease\MCLauncher\MCLauncher.exe",
    r"C:\Program Files\Netease\MCLauncher\MCLauncher.exe",
    r"C:\Program Files (x86)\Netease\MCLauncher\MCLauncher3.exe",
    r"C:\Program Files (x86)\Netease\MCLauncher\x64\MCLauncher.exe",
    r"C:\Program Files (x86)\Netease\MCLauncher\bin\MCLauncher.exe",
    r"D:\Program Files (x86)\Netease\MCLauncher\MCLauncher.exe",
    r"D:\Netease\MCLauncher\MCLauncher.exe",
    r"E:\Netease\MCLauncher\MCLauncher.exe",
]
_PF_ROOTS = [
    r"C:\Program Files (x86)\Netease",
    r"C:\Program Files\Netease",
]
_EXE_NAMES = ("mcLauncher.exe", "mcLauncher3.exe")


def _looks_like_netease_mc(path):
    d = path if os.path.isdir(path) else os.path.dirname(path)
    try:
        for n in os.listdir(d):
            if n.lower() in _EXE_NAMES:
                return os.path.join(d, n)
    except Exception:
        pass
    return ""


def _scan_tree(root, depth=3):
    hits = []
    base = root.count(os.sep)
    for cur, dirs, files in os.walk(root):
        if cur.count(os.sep) - base > depth:
            dirs[:] = []
            continue
        for f in files:
            if f.lower() in _EXE_NAMES:
                hits.append(os.path.join(cur, f))
    return hits


def _from_registry():
    hits = []
    try:
        import winreg
    except Exception:
        return hits
    roots = [
        (winreg.HKEY_LOCAL_MACHINE,
         r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_LOCAL_MACHINE,
         r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_CURRENT_USER,
         r"Software\Microsoft\Windows\CurrentVersion\Uninstall"),
    ]
    for hive, sub in roots:
        try:
            key = winreg.OpenKey(hive, sub)
        except Exception:
            continue
        n = 0
        try:
            n = winreg.QueryInfoKey(key)[0]
        except Exception:
            pass
        for i in range(n):
            try:
                name = winreg.EnumKey(key, i)
                k2 = winreg.OpenKey(key, name)
                dn = ""
                loc = ""
                pub = ""
                for j in range(winreg.QueryInfoKey(k2)[1]):
                    vn, vv, _t = winreg.EnumValue(k2, j)
                    if vn == "DisplayName":
                        dn = str(vv)
                    elif vn in ("InstallLocation", "DisplayIcon"):
                        loc = str(vv).strip('"').split(",")[0]
                    elif vn == "Publisher":
                        pub = str(vv)
                winreg.CloseKey(k2)
                if not dn:
                    continue
                low = dn.lower()
                if "网易" not in dn and "netease" not in (pub + dn).lower():
                    continue
                if ("我的世界" not in dn and "minecraft" not in low
                        and "mc" not in name.lower()):
                    continue
                if loc and os.path.isdir(loc):
                    exe = _looks_like_netease_mc(loc)
                    if exe:
                        hits.append(exe)
            except Exception:
                continue
        try:
            winreg.CloseKey(key)
        except Exception:
            pass
    return hits


def list_installed(saved=""):
    found = []
    if saved and os.path.isfile(saved):
        found.append(saved)
    for p in _COMMON:
        if os.path.isfile(p):
            found.append(p)
    for root in _PF_ROOTS:
        if os.path.isdir(root):
            for p in _scan_tree(root):
                found.append(p)
    for p in _from_registry():
        found.append(p)

    uniq = []
    seen = set()
    for p in found:
        try:
            key = os.path.normcase(os.path.abspath(p))
        except Exception:
            continue
        if key in seen:
            continue
        d = os.path.dirname(key)
        if "netease" not in key and "网易" not in p:
            continue
        if "cloudmusic" in key or "网易云音乐" in p:
            continue
        seen.add(key)
        label = "%s  ·  %s" % (os.path.basename(p), os.path.dirname(p))
        uniq.append({"label": label, "path": p})
    return uniq


def launch(item):
    path = (item or {}).get("path") or ""
    if not path or not os.path.isfile(path):
        return False, "找不到网易版启动器：%s" % (path or "(空)")
    try:
        kwargs = {"cwd": os.path.dirname(path), "close_fds": True}
        if sys.platform == "win32":
            kwargs["creationflags"] = 0x00000008
        subprocess.Popen([path], **kwargs)
        return True, "已启动网易版官方启动器：%s（登录和下载都在它自己的界面里，OMC 没有碰它任何文件）" % path
    except Exception as e:
        return False, "启动失败：%r" % (e,)


def open_site():
    try:
        os.startfile(SITE)
        return True
    except Exception:
        try:
            import webbrowser
            if webbrowser.open(SITE):
                return True
        except Exception:
            pass
        try:
            subprocess.Popen(["cmd", "/c", "start", "", SITE])
            return True
        except Exception:
            return False
