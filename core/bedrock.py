
import json
import os
import subprocess
import sys

CREATE_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0


KNOWN = {
    "Microsoft.MinecraftUWP": "基岩版（正式版）",
    "Microsoft.MinecraftWindowsBeta": "基岩版（预览版）",
}

STORE_URL = "ms-windows-store://pdp/?productid=9NBLGGH2JHXJ"
STORE_PDP = "https://apps.microsoft.com/detail/9nblggh2jhxj"


def _ps(cmd, timeout=25):
    if sys.platform != "win32":
        return ""
    try:
        r = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", cmd],
            capture_output=True, text=True, timeout=timeout,
            encoding="utf-8", errors="replace",
            creationflags=CREATE_NO_WINDOW)
        return (r.stdout or "").strip()
    except Exception:
        return ""


def list_installed():
    ps = ("Get-AppxPackage Microsoft.MinecraftUWP,"
          "Microsoft.MinecraftWindowsBeta | "
          "Select-Object Name,PackageFamilyName,Version | "
          "ConvertTo-Json -Compress")
    raw = _ps(ps)
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except Exception:
        return []
    if isinstance(data, dict):
        data = [data]
    out = []
    for d in data:
        nm = d.get("Name") or ""
        fam = d.get("PackageFamilyName") or ""
        if not fam:
            continue
        out.append({
            "name": nm,
            "label": KNOWN.get(nm, nm),
            "family": fam,
            "version": d.get("Version") or "",
        })

    out.sort(key=lambda r: 0 if r["name"] == "Microsoft.MinecraftUWP" else 1)
    return out


def launch(entry):
    if not entry or not entry.get("family"):
        return False, "没有可用的基岩版"
    uri = "shell:AppsFolder\\%s!App" % entry["family"]
    try:
        subprocess.Popen(["explorer.exe", uri],
                         creationflags=CREATE_NO_WINDOW)
        return True, "已启动 " + (entry.get("label") or "基岩版")
    except Exception as e:
        return False, str(e)


def open_store():
    try:
        os.startfile(STORE_URL)
        return True
    except Exception:
        try:
            os.startfile(STORE_PDP)
            return True
        except Exception:
            return False
