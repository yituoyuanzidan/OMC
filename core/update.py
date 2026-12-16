
import json
import os
import re
import sys
import time
import urllib.request

VERSION = "1.7.69"
DEFAULT_SOURCE = "https://yituoyuanzidan.github.io/omc-launcher-site4/"
TIMEOUT = 8



STAT_TOPIC = "omc-stat-7k2p9m4v-run"
_PINGED = [False]





META_RE = re.compile(
    r"<meta\s+name=[\"']omc-update[\"']\s+content=([\"'])(.*?)\1",
    re.S | re.I)


def _cfg_path():
    return os.path.join(os.path.expanduser("~"), ".simple_mc_launcher")


def _exe_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _load_source():
    try:
        with open(os.path.join(_cfg_path(), "config.json"), "r",
                  encoding="utf-8") as f:
            cfg = json.load(f)
        url = (cfg.get("update_url") or "").strip()
        if url:
            return url
    except Exception:
        pass
    try:
        with open(os.path.join(_exe_dir(), "update_source.txt"), "r",
                  encoding="utf-8") as f:
            url = f.read().strip()
        if url:
            return url
    except Exception:
        pass
    return DEFAULT_SOURCE


def _parse_version(text):
    nums = []
    for part in str(text or "").replace("v", "").split("."):
        digits = ""
        for ch in part:
            if ch.isdigit():
                digits += ch
            else:
                break
        nums.append(int(digits) if digits else 0)
    while len(nums) < 3:
        nums.append(0)
    return tuple(nums[:4])


def is_newer(remote, local=None):
    return _parse_version(remote) > _parse_version(local or VERSION)


def _fix_json_backslashes(s):
    out = []
    i = 0
    n = len(s)
    valid = '"\\/bfnrtu'
    while i < n:
        ch = s[i]
        if ch != "\\":
            out.append(ch)
            i += 1
            continue
        nxt = s[i + 1] if i + 1 < n else ""
        if nxt in valid:
            out.append(ch)
            out.append(nxt)
            i += 2
        else:
            out.append("\\\\")
            i += 1
    return "".join(out)


def _loads_tolerant(text):
    try:
        return json.loads(text)
    except Exception:
        return json.loads(_fix_json_backslashes(text))


def _parse_manifest(text):
    s = (text or "").strip()
    if s.startswith("{"):
        return _loads_tolerant(s)
    m = META_RE.search(text or "")
    if not m:
        raise ValueError("清单页面里没找到 omc-update")
    import html as _html
    return _loads_tolerant(_html.unescape(m.group(2)))


def check(url=None, timeout=TIMEOUT):
    from . import http
    base = (url or _load_source()).strip()
    if not base.lower().startswith(("http://", "https://")):
        raise ValueError("更新地址不是 http(s) 链接：%s" % base)


    last = None
    for cand in (base, base.rstrip("/")):
        try:




            sep = "&" if "?" in cand else "?"
            u = "%s%somc_ts=%d" % (cand, sep, int(time.time() * 1000))
            raw = http._read_url(
                u, "official", timeout=max(6, timeout), retries=2,
                headers={"Cache-Control": "no-cache", "Pragma": "no-cache"})
            data = _parse_manifest(raw[: 512 * 1024].decode("utf-8", "replace"))
            if not isinstance(data, dict):
                raise ValueError("清单格式不正确")
            ping()
            return data
        except Exception as e:
            last = e
    raise last if last else ValueError("清单格式不正确")


def install_id():
    path = os.path.join(_cfg_path(), "install_id")
    try:
        with open(path, "r", encoding="utf-8") as f:
            val = f.read().strip()
        if len(val) >= 6:
            return val
    except Exception:
        pass
    import secrets
    val = secrets.token_hex(8)
    try:
        os.makedirs(_cfg_path(), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(val)
    except Exception:
        pass
    return val


def ping():
    if _PINGED[0]:
        return
    _PINGED[0] = True
    import threading
    import time

    def _work():
        try:
            plat = "win" if sys.platform.startswith("win") else sys.platform
            body = json.dumps({
                "t": "run", "ver": VERSION, "os": plat,
                "uid": install_id(), "ts": int(time.time()),
            }, ensure_ascii=False).encode("utf-8")
            req = urllib.request.Request(
                "https://ntfy.sh/" + STAT_TOPIC, data=body, method="POST",
                headers={"Title": "OMC run", "User-Agent": "OMC/%s" % VERSION})
            urllib.request.urlopen(req, timeout=8).read()
        except Exception:
            pass

    try:
        threading.Thread(target=_work, daemon=True).start()
    except Exception:
        pass

