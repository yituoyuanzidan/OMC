
from __future__ import annotations

import json
import os


def _path():
    root = os.path.join(os.path.expanduser("~"), ".simple_mc_launcher")
    return os.path.join(root, "bugland_roles.json")


def load():
    try:
        with open(_path(), "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, list):
            return [x for x in data if isinstance(x, dict) and x.get("offline")]
    except Exception:
        pass
    return []


def save(items):
    try:
        os.makedirs(os.path.dirname(_path()), exist_ok=True)
        with open(_path(), "w", encoding="utf-8") as f:
            json.dump(items, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def get(offline):
    key = (offline or "").strip().lower()
    if not key:
        return None
    for x in load():
        if str(x.get("offline") or "").strip().lower() == key:
            return x
    return None


def upsert(offline, kind, account, secret="", role_name="", character_id=""):
    offline = (offline or "").strip()
    account = (account or "").strip()
    if not offline or not account:
        return False
    items = load()
    key = offline.lower()
    items = [x for x in items
             if str(x.get("offline") or "").strip().lower() != key]
    items.insert(0, {
        "offline": offline,
        "kind": kind or "4399",
        "account": account,
        "secret": secret or "",
        "role_name": role_name or "",
        "character_id": str(character_id or ""),
    })
    save(items)
    return True


def remove(offline):
    key = (offline or "").strip().lower()
    items = [x for x in load()
             if str(x.get("offline") or "").strip().lower() != key]
    save(items)
