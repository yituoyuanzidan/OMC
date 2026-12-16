
import json
import os

_FILE_NAME = "notify.json"
_CACHE = {}


def _path():
    d = os.path.join(os.path.expanduser("~"), ".simple_mc_launcher")
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, _FILE_NAME)


def _blank():
    return {"global_dnd": False, "no_sound": False,
            "friends": {}, "groups": {}}


def load():
    p = _path()
    try:
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
        if not isinstance(d, dict):
            return _blank()
    except Exception:
        return _blank()
    base = _blank()
    base.update({k: v for k, v in d.items() if k in base})
    for key in ("friends", "groups"):
        if not isinstance(base.get(key), dict):
            base[key] = {}
    return base


def save(data):
    p = _path()
    tmp = p + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp, p)
    except Exception:
        pass


def friend(name):
    return (load().get("friends") or {}).get(name or "", {}) or {}


def group(gid):
    return (load().get("groups") or {}).get(gid or "", {}) or {}


def set_friend(name, **flags):
    if not name:
        return
    d = load()
    row = d["friends"].get(name) or {}
    row.update({k: bool(v) for k, v in flags.items()})
    d["friends"][name] = row
    save(d)


def set_group(gid, **flags):
    if not gid:
        return
    d = load()
    row = d["groups"].get(gid) or {}
    row.update({k: bool(v) for k, v in flags.items()})
    d["groups"][gid] = row
    save(d)


def set_global(key, on):
    d = load()
    d[key] = bool(on)
    save(d)


def global_dnd():
    return bool(load().get("global_dnd"))


def no_sound():
    return bool(load().get("no_sound"))


def is_star(name):
    return bool(friend(name).get("star"))


def is_pinned_friend(name):
    return bool(friend(name).get("pin"))


def is_pinned_group(gid):
    return bool(group(gid).get("pin"))


def should_alert(name=None, gid=None, mention=False):
    d = load()
    if name and (d["friends"].get(name) or {}).get("star"):

        return True, True
    if name and (d["friends"].get(name) or {}).get("dnd"):
        return False, False
    if gid and (d["groups"].get(gid) or {}).get("dnd"):
        return False, False
    if d.get("global_dnd"):
        return False, False
    if mention:

        return True, True
    return True, not bool(d.get("no_sound"))
