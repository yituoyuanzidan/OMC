
from __future__ import annotations

import json
import os
import re
import zipfile


_VER_RE = re.compile(r"(\d+)\.(\d+)(?:\.(\d+))?")


def _parse_ver(text):
    m = _VER_RE.search(str(text or ""))
    if not m:
        return None
    return tuple(int(x or 0) for x in m.groups())


def _read_json(z, name):
    try:
        return json.loads(z.read(name).decode("utf-8", "replace"))
    except Exception:
        return None


def mod_meta(path):
    out = {"id": "", "name": os.path.basename(path), "loaders": set(),
           "depends": [], "mc": []}
    try:
        with zipfile.ZipFile(path) as z:
            names = set(z.namelist())
            if "fabric.mod.json" in names:
                d = _read_json(z, "fabric.mod.json") or {}
                out["id"] = str(d.get("id") or "")
                out["name"] = str((d.get("name") or out["name"]))
                out["loaders"].add("fabric")
                dep = d.get("depends") or {}
                if isinstance(dep, dict):
                    out["depends"] = [k for k in dep
                                      if k not in ("minecraft", "java", "fabricloader")]
                    mv = dep.get("minecraft")
                    if isinstance(mv, str):
                        out["mc"].append(mv)
            elif "META-INF/mods.toml" in names or "META-INF/neoforge.mods.toml" in names:
                raw = z.read("META-INF/neoforge.mods.toml" if
                             "META-INF/neoforge.mods.toml" in names
                             else "META-INF/mods.toml").decode("utf-8", "replace")
                loader = "neoforge" if "neoforge" in raw.lower()[:800] else "forge"
                out["loaders"].add(loader)
                m = re.search(r'modId\s*=\s*"([^"]+)"', raw)
                if m:
                    out["id"] = m.group(1)
                m = re.search(r'displayName\s*=\s*"([^"]+)"', raw)
                if m:
                    out["name"] = m.group(1)
                for dm in re.finditer(r'\[\[dependencies\.[^\]]+\]\][^\[]*?'
                                      r'modId\s*=\s*"([^"]+)"', raw, re.S):
                    dep = dm.group(1)
                    if dep not in ("minecraft", "forge", "neoforge", "java"):
                        out["depends"].append(dep)
                for vm in re.finditer(r'versionRange\s*=\s*"\[?([^",\]]+)', raw):
                    if _VER_RE.search(vm.group(1)):
                        out["mc"].append(vm.group(1))
                        break
            elif "mcmod.info" in names:
                d = _read_json(z, "mcmod.info") or []
                first = d[0] if isinstance(d, list) and d else {}
                out["id"] = str(first.get("modid") or "")
                out["name"] = str(first.get("name") or out["name"])
    except Exception:
        pass
    return out


def scan(mods_dir):
    out = {}
    try:
        for fn in os.listdir(mods_dir):
            if fn.lower().endswith(".jar"):
                out[fn] = mod_meta(os.path.join(mods_dir, fn))
    except Exception:
        pass
    return out


def missing_deps(mods_dir):
    info = scan(mods_dir)
    have = {m["id"] for m in info.values() if m["id"]}
    missing = {}
    for fn, m in info.items():
        for dep in m["depends"]:
            if dep and dep not in have:
                missing.setdefault(dep, []).append(fn)
    return sorted(missing.items())


def incompatible(mods_dir, mc_version="", loader=""):
    info = scan(mods_dir)
    want = _parse_ver(mc_version)
    bad = []
    for fn, m in info.items():
        if loader:
            l = loader.lower()
            if m["loaders"] and l not in m["loaders"]:
                if not (l == "neoforge" and "forge" in m["loaders"]) and \
                   not (l == "fabric" and "quilt" in m["loaders"]):
                    bad.append((fn, "加载器不符（%s）" % "/".join(sorted(m["loaders"]))))
                    continue
        if want and m["mc"]:
            ok = False
            for rng in m["mc"]:
                lo = _parse_ver(str(rng).replace(">=", "").replace("<=", ""))
                if lo and want >= lo:
                    ok = True
                    break
                if lo and want < lo and ">=" not in str(rng):
                    ok = False
            if not ok:
                bad.append((fn, "版本范围不符（%s）" % m["mc"][0][:24]))
    return bad


def disable(paths):
    n = 0
    for p in paths:
        try:
            if os.path.isfile(p) and not p.lower().endswith(".disabled"):
                os.rename(p, p + ".disabled")
                n += 1
        except Exception:
            pass
    return n
