
from __future__ import annotations

import os
import random


def _dir():
    try:
        from .platform_utils import data_dir
        return data_dir()
    except Exception:
        return os.path.join(os.path.expanduser("~"), ".simple_mc_launcher")


def pool_path():
    return os.path.join(_dir(), "bugland_accounts.txt")


def used_path():
    return os.path.join(_dir(), "bugland_accounts.used")


def parse(line):
    s = (line or "").strip()
    for sep in ("----", "----", "\t"):
        if sep in s:
            a, _, b = s.partition(sep)
            a, b = a.strip(), b.strip()
            if "@" in a and b:
                return a, b
    return "", ""


def load():
    p = pool_path()
    if not os.path.isfile(p):
        return []
    out = []
    try:
        for line in open(p, encoding="utf-8", errors="ignore"):
            em, pw = parse(line)
            if em:
                out.append((em, pw))
    except Exception:
        pass
    return out


def _used():
    p = used_path()
    if not os.path.isfile(p):
        return set()
    try:
        return {l.strip() for l in open(p, encoding="utf-8") if l.strip()}
    except Exception:
        return set()


def mark_used(email):
    try:
        with open(used_path(), "a", encoding="utf-8") as f:
            f.write(email + "\n")
    except Exception:
        pass


def pick_random():
    rows = load()
    if not rows:
        return "", "", False
    used = _used()
    fresh = [r for r in rows if r[0] not in used]
    if fresh:
        em, pw = random.choice(fresh)
        return em, pw, False
    em, pw = random.choice(rows)
    return em, pw, True


def add_lines(text):
    n = 0
    p = pool_path()
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "a", encoding="utf-8") as f:
        for line in (text or "").splitlines():
            em, pw = parse(line)
            if em:
                f.write("%s----%s\n" % (em, pw))
                n += 1
    return n
