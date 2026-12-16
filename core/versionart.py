
from __future__ import annotations

import hashlib
import json
import os
import re
import threading
import time

NOTES_URL = "https://launchercontent.mojang.com/v2/javaPatchNotes.json"
HOST = "https://launchercontent.mojang.com"
_TTL = 6 * 3600.0
_FAIL_TTL = 3600.0

_LOCK = threading.Lock()
_INDEX = {"t": 0.0, "map": None}
_FAIL = {}


def _dir() -> str:
    try:
        from .platform_utils import data_dir
        d = os.path.join(data_dir(), "versionart")
    except Exception:
        d = os.path.join(os.path.expanduser("~"), ".simple_mc_launcher", "versionart")
    try:
        os.makedirs(d, exist_ok=True)
    except Exception:
        return ""
    return d


def _safe(vid: str) -> str:
    return re.sub(r"[^0-9A-Za-z._-]", "_", vid)[:60]


def _fetch_json(url: str, timeout: float = 8.0):
    try:
        from . import http
        return http.fetch_json(url, "official", timeout=timeout, retries=1)
    except Exception:
        pass
    try:
        import urllib.request
        req = urllib.request.Request(url, headers={"User-Agent": "OMC/1.0"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8", "replace"))
    except Exception:
        return None


def _index() -> dict:
    now = time.time()
    if _INDEX["map"] is not None and (now - _INDEX["t"]) < _TTL:
        return _INDEX["map"]
    data = _fetch_json(NOTES_URL)
    out = {}
    for e in (data or {}).get("entries") or []:
        v = str(e.get("version") or "").strip()
        url = ((e.get("image") or {}).get("url") or "").strip()
        if not v or not url:
            continue
        base = url.rsplit("/", 1)[-1].lower()

        if base == "header540x540.jpg":
            continue
        if url.startswith("/"):
            url = HOST + url
        out[v] = url
    if out:
        _INDEX["map"] = out
        _INDEX["t"] = now
    return _INDEX["map"] or {}


def url_for(version: str) -> str:
    v = str(version or "").strip()
    if not v:
        return ""
    return _index().get(v, "")


def get(version: str) -> str:
    v = str(version or "").strip()
    if not v:
        return ""
    d = _dir()
    if not d:
        return ""
    path = os.path.join(d, _safe(v) + ".img")
    try:
        if os.path.exists(path) and os.path.getsize(path) > 2048:
            return path
    except Exception:
        pass

    now = time.time()
    with _LOCK:
        failed_at = _FAIL.get(v)
    if failed_at and (now - failed_at) < _FAIL_TTL:
        return ""

    url = url_for(v)
    if not url:
        with _LOCK:
            _FAIL[v] = now
        return ""

    try:
        from . import http
        data = http._read_url(url, "official", timeout=10, retries=1)
    except Exception:
        data = b""
    if not data:
        try:
            import urllib.request
            req = urllib.request.Request(url, headers={"User-Agent": "OMC/1.0"})
            with urllib.request.urlopen(req, timeout=10) as r:
                data = r.read()
        except Exception:
            data = b""

    if len(data) < 2048:
        with _LOCK:
            _FAIL[v] = now
        return ""
    try:
        tmp = path + ".tmp"
        with open(tmp, "wb") as f:
            f.write(data)
        os.replace(tmp, path)
        return path
    except Exception:
        with _LOCK:
            _FAIL[v] = now
        return ""


def count_cached() -> int:
    d = _dir()
    try:
        return len([f for f in os.listdir(d) if f.endswith(".img")])
    except Exception:
        return 0


if __name__ == "__main__":
    import sys
    idx = _index()
    print("官方宣传图版本数:", len(idx))
    for v in ("26.4", "26.3", "1.21.11", "1.21.1", "1.7.10", "26.4.1-rc-1"):
        p = get(v)
        print(f"  {v:<12} -> {p or '(无官方图)'}  {os.path.getsize(p) if p else 0} bytes")
