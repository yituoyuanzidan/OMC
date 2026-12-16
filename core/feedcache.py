
from __future__ import annotations

import hashlib
import json
import os
import threading
import time

_LOCK = threading.Lock()
_MAX_ENTRIES = 400


def _dir() -> str:
    try:
        from .platform_utils import data_dir
        d = os.path.join(data_dir(), "feedcache")
    except Exception:
        d = os.path.join(os.path.expanduser("~"), ".simple_mc_launcher", "feedcache")
    os.makedirs(d, exist_ok=True)
    return d


def _path() -> str:
    return os.path.join(_dir(), "index.json")


def _load() -> dict:
    try:
        with open(_path(), "r", encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _save(d: dict) -> None:
    try:
        p = _path()
        tmp = p + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
        os.replace(tmp, p)
    except Exception:
        pass


def _key(parts) -> str:
    raw = json.dumps(parts, ensure_ascii=False, sort_keys=True)
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()


def get(parts, ttl: float = 600.0):
    k = _key(parts)
    with _LOCK:
        d = _load()
        rec = d.get(k)
    if not rec:
        return None
    if time.time() - float(rec.get("t") or 0) > ttl:
        return None
    return rec.get("v")


def put(parts, value) -> None:
    if value is None:
        return
    k = _key(parts)
    with _LOCK:
        d = _load()
        d[k] = {"t": time.time(), "v": value}
        if len(d) > _MAX_ENTRIES:
            old = sorted(d.items(), key=lambda kv: kv[1].get("t") or 0)
            for kk, _v in old[: len(d) - _MAX_ENTRIES]:
                d.pop(kk, None)
        _save(d)


def clear() -> None:
    with _LOCK:
        _save({})
