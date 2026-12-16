
import os
import subprocess
import sys
import tempfile

_PS_TEMPLATE = """$ErrorActionPreference='Stop'
try {{
  Add-MpPreference -ExclusionPath '{dir}'
  Add-MpPreference -ExclusionProcess '{exe}'
  'ok' | Out-File -FilePath '{out}' -Encoding utf8
}} catch {{
  ('fail: ' + $_.Exception.Message) | Out-File -FilePath '{out}' -Encoding utf8
}}
"""


def supported():
    return sys.platform.startswith("win")


def install_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _ps_no_window():
    return getattr(subprocess, "CREATE_NO_WINDOW", 0)


def excluded_paths():
    if not supported():
        return []
    try:
        r = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             "(Get-MpPreference).ExclusionPath"],
            capture_output=True, text=True, timeout=30,
            creationflags=_ps_no_window())
    except Exception:
        return []
    out = []
    for line in (r.stdout or "").splitlines():
        s = line.strip().strip('"').strip("'")
        if not s:
            continue
        low = s.lower()

        if low.startswith("n/a") or "exclusions" in low or "administrator" in low:
            continue
        out.append(s)
    return out


def already_excluded(extra_dirs=()):
    here = os.path.abspath(install_dir()).lower().replace("/", "\\")
    targets = [here] + [os.path.abspath(d).lower().replace("/", "\\")
                        for d in extra_dirs if d]
    for p in excluded_paths():
        p = p.lower().replace("/", "\\").rstrip("\\")
        if not p:
            continue
        for t in targets:
            if t == p or t.startswith(p + "\\"):
                return True
    return False


def add_exclusion(timeout=180):
    if not supported():
        return False, "只有 Windows 需要这一步"
    d = install_dir().replace("'", "''")
    exe = os.path.basename(sys.executable) if getattr(sys, "frozen", False) \
        else "OMC.exe"
    out = os.path.join(tempfile.gettempdir(), "omc_av_result.txt")
    try:
        if os.path.exists(out):
            os.remove(out)
    except OSError:
        pass
    script = _PS_TEMPLATE.format(dir=d, exe=exe, out=out.replace("'", "''"))
    ps1 = os.path.join(tempfile.gettempdir(), "omc_av_whitelist.ps1")

    with open(ps1, "w", encoding="utf-8-sig") as f:
        f.write(script)

    cmd = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
           "-Command",
           "Start-Process powershell -Verb RunAs -WindowStyle Hidden "
           "-ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-File','%s' "
           "-Wait" % ps1]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout,
                           creationflags=getattr(subprocess,
                                                 "CREATE_NO_WINDOW", 0))
    except subprocess.TimeoutExpired:
        return False, "超时：UAC 窗口可能还开着，点「是」后可以再试一次"
    except Exception as e:
        return False, "启动提权失败：%s" % e

    if os.path.exists(out):
        try:
            txt = open(out, encoding="utf-8", errors="replace").read().strip()
        except OSError:
            txt = ""
        if txt.startswith("ok"):
            return True, "已加入白名单：%s" % install_dir()
        if txt:
            return False, txt
    err = (r.stderr or "").strip()
    if "canceled" in err.lower() or "取消" in err:
        return False, "已取消"
    return False, err or "没有拿到结果，可能没点 UAC 的「是」"
