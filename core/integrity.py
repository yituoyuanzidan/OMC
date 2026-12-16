
from __future__ import annotations

import hashlib
import json
import os

CHUNK = 1 << 20


def _sha1(path: str) -> str:
    h = hashlib.sha1()
    try:
        with open(path, "rb") as f:
            while True:
                b = f.read(CHUNK)
                if not b:
                    break
                h.update(b)
        return h.hexdigest()
    except Exception:
        return ""


def _load(vdir: str, vid: str):
    p = os.path.join(vdir, vid + ".json")
    if not os.path.isfile(p):
        return None
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception:
        return None


def _chain(gdir: str, vid: str):
    vdir = os.path.join(gdir, "versions")
    out, cur, seen = [], vid, set()
    while cur and cur not in seen:
        seen.add(cur)
        vj = _load(vdir, cur)
        if not vj:
            break
        out.insert(0, (cur, vj))
        cur = vj.get("inheritsFrom")
    return out


def expected_files(gdir: str, vid: str):
    rows = []
    for name, vj in _chain(gdir, vid):
        jar = os.path.join(gdir, "versions", name, name + ".jar")
        if "jar" not in (vj.get("inheritsFrom") and "skip" or ""):
            rows.append((jar, "", "jar"))
        for lib in vj.get("libraries") or []:
            art = (lib.get("downloads") or {}).get("artifact") or {}
            path = art.get("path")
            if not path:
                continue
            rows.append((os.path.join(gdir, "libraries", path.replace("/", os.sep)),
                         art.get("sha1") or "", "libraries"))
        idx = ((vj.get("assetIndex") or {}).get("id") or "")
        if idx:
            ai = os.path.join(gdir, "assets", "indexes", idx + ".json")
            rows.append((ai, (vj.get("assetIndex") or {}).get("sha1") or "", "assets"))
            try:
                objs = json.load(open(ai, encoding="utf-8")).get("objects") or {}
                for _k, o in list(objs.items())[:4000]:
                    h = o.get("hash") or ""
                    if h:
                        rows.append((os.path.join(gdir, "assets", "objects",
                                                  h[:2], h), h, "assets"))
            except Exception:
                pass

    seen, uniq = set(), []
    for r in rows:
        if r[0] in seen:
            continue
        seen.add(r[0])
        uniq.append(r)
    return uniq


def check(gdir: str, vid: str, deep: bool = True, limit: int = 0):
    rows = expected_files(gdir, vid)
    if limit:
        rows = rows[:limit]
    missing, mismatch = [], []
    for path, sha, kind in rows:
        if not os.path.isfile(path) or os.path.getsize(path) == 0:
            missing.append((path, kind))
            continue
        if deep and sha:
            got = _sha1(path)
            if got and got != sha:
                mismatch.append((path, kind))
    return {"ok": not missing and not mismatch, "missing": missing,
            "mismatch": mismatch, "total": len(rows),
            "checked": len(rows) - len(missing)}


def files_to_fix(gdir: str, vid: str, deep: bool = True):
    rows = []
    checked = check(gdir, vid, deep=deep)
    bad = {path for path, _k in (checked["missing"] + checked["mismatch"])}
    if not bad:
        return []

    asset_base = "https://resources.download.minecraft.net/"
    urls = {}
    for name, vj in _chain(gdir, vid):
        cli = ((vj.get("downloads") or {}).get("client") or {})
        if cli.get("url"):
            jar = os.path.join(gdir, "versions", name, name + ".jar")
            urls[jar] = (cli.get("sha1") or "", cli["url"])
        for lib in vj.get("libraries") or []:
            art = (lib.get("downloads") or {}).get("artifact") or {}
            if not art.get("path"):
                continue
            urls[os.path.join(gdir, "libraries", art["path"].replace("/", os.sep))] = (
                art.get("sha1") or "", art.get("url") or "")

    for path in bad:
        if path in urls:
            sha, url = urls[path]
            rows.append((path, sha, url))
            continue

        name = os.path.basename(path)
        if len(name) == 40 and os.sep + "objects" + os.sep in path:
            rows.append((path, name, asset_base + name[:2] + "/" + name))
    return rows


if __name__ == "__main__":
    import sys
    from . import config
    vid = sys.argv[1] if len(sys.argv) > 1 else "1.21.11"
    gd = sys.argv[2] if len(sys.argv) > 2 else config.Config().get("game_dir")
    r = check(gd, vid, deep=False)
    print("版本 %s | 应有 %d 个文件 | 缺 %d | 缺(示例) %s"
          % (vid, r["total"], len(r["missing"]),
             [os.path.relpath(p, gd) for p, _ in r["missing"][:5]]))
