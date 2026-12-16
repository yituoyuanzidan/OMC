
from __future__ import annotations

import hashlib
import json
import os
import random
import re
import shutil
import socket
import time
import uuid as _uuid





LOCAL_ONLY_FIELDS = [
    "hostname", "user_profile_name", "disk_serial", "mac_address", "smbios_uuid",
    "cpu_id", "gpu_pci_id", "monitor_edid", "installed_software", "os_build",
    "timezone", "locale", "java_home", "launcher_path",
]


def hostname() -> str:
    try:
        return socket.gethostname()
    except Exception:
        return ""


def offline_uuid(name: str) -> str:
    return str(_uuid.UUID(bytes=hashlib.md5(
        ("OfflinePlayer:" + name).encode("utf-8")).digest(), version=3))


def random_uuid() -> str:
    return str(_uuid.uuid4())



def prepare_profile(root: str, name: str, *, uuid_mode: str = "random",
                    proxy: str = "", template_dir: str = "") -> dict:
    tag = re.sub(r"[^0-9A-Za-z_.-]", "_", name)[:24]
    gdir = os.path.join(root, "iso_" + tag)
    os.makedirs(gdir, exist_ok=True)

    if uuid_mode == "offline":
        pid = offline_uuid(name)
    elif uuid_mode == "random":
        pid = random_uuid()
    else:
        pid = uuid_mode

    prof = {
        "name": name,
        "uuid": pid,
        "game_dir": gdir,
        "proxy": proxy,
        "created": int(time.time()),

        "prefs": {
            "mouseSensitivity": round(random.uniform(0.40, 0.62), 3),
            "fov": random.randint(68, 78),
            "guiScale": random.choice([2, 3]),
            "lang": "zh_cn",
            "maxFps": random.choice([120, 144, 165, 240]),
        },
    }
    _write_options(gdir, template_dir, prof["prefs"])
    _write_profile(gdir, prof)
    return prof


def _write_options(gdir: str, template: str, prefs: dict) -> None:
    src = os.path.join(template, "options.txt") if template else ""
    lines = []
    if src and os.path.isfile(src):
        lines = open(src, encoding="utf-8", errors="ignore").read().splitlines()
    out, seen = [], set()
    for ln in lines:
        k = ln.split(":", 1)[0]
        if k in prefs:
            out.append("%s:%s" % (k, prefs[k]))
            seen.add(k)
        else:
            out.append(ln)
    for k, v in prefs.items():
        if k not in seen:
            out.append("%s:%s" % (k, v))
    open(os.path.join(gdir, "options.txt"), "w", encoding="utf-8").write("\n".join(out) + "\n")

    os.makedirs(os.path.join(gdir, "config"), exist_ok=True)
    open(os.path.join(gdir, "servers.dat"), "ab").close()


def _write_profile(gdir: str, prof: dict) -> None:
    open(os.path.join(gdir, "omc_profile.json"), "w", encoding="utf-8").write(
        json.dumps({k: prof[k] for k in ("name", "uuid", "proxy", "created")},
                   ensure_ascii=False, indent=2))


def load_profile(gdir: str) -> dict:
    p = os.path.join(gdir, "omc_profile.json")
    if os.path.isfile(p):
        return json.load(open(p, encoding="utf-8"))
    return {}



LEAK_PATTERNS = [
    (re.compile(r"[A-Za-z]:\\Users\\[^\\\s\"']+"), "<user>"),
    (re.compile(r"/home/[^/\s\"']+"), "<user>"),
    (re.compile(r"\\\\([A-Za-z0-9_.-]+)\\"), r"\\<host>\\"),
    (re.compile(r"([a-f0-9]{2}:){5}[a-f0-9]{2}", re.I), "<mac>"),
    (re.compile(r"\b[A-Z0-9]{4}-[A-Z0-9]{4}\b"), "<disk>"),
]


def scrub_gamedir(gdir: str, *, remove_logs: bool = True) -> dict:
    stat = {"removed": 0, "scrubbed_files": 0}
    for junk in ("crash-reports", "logs", "debug", ".mixin.out"):
        p = os.path.join(gdir, junk)
        if remove_logs and os.path.isdir(p):
            shutil.rmtree(p, ignore_errors=True)
            stat["removed"] += 1


    uc = os.path.join(gdir, "usercache.json")
    if os.path.isfile(uc):
        try:
            prof = load_profile(gdir)
            keep = [e for e in json.load(open(uc, encoding="utf-8"))
                    if e.get("name") == prof.get("name")]
            json.dump(keep, open(uc, "w", encoding="utf-8"), ensure_ascii=False)
            stat["scrubbed_files"] += 1
        except Exception:
            open(uc, "w", encoding="utf-8").write("[]")
            stat["scrubbed_files"] += 1


    for name in ("launcher_profiles.json", "launcher_accounts.json"):
        p = os.path.join(gdir, name)
        if os.path.isfile(p):
            try:
                d = json.load(open(p, encoding="utf-8"))
                if isinstance(d, dict):
                    d.pop("clientToken", None)
                    d.pop("authenticationDatabase", None)
                    if "profiles" in d and isinstance(d["profiles"], dict):

                        prof = load_profile(gdir)
                        for k in list(d["profiles"].keys()):
                            if prof.get("name") and d["profiles"][k].get("name") != prof["name"]:
                                d["profiles"].pop(k, None)
                json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False)
                stat["scrubbed_files"] += 1
            except Exception:
                pass


    for rel in ("options.txt", "servers.dat", "config", "saves"):
        target = os.path.join(gdir, rel)
        if os.path.isfile(target):
            _scrub_text(target, stat)
    return stat


def _scrub_text(path: str, stat: dict) -> None:
    try:
        raw = open(path, "rb").read()
        if b"\x00" in raw[:2048]:
            return
        txt = raw.decode("utf-8", "ignore")
        new = txt
        for pat, rep in LEAK_PATTERNS:
            new = pat.sub(rep, new)
        if new != txt:
            open(path, "w", encoding="utf-8").write(new)
            stat["scrubbed_files"] += 1
    except Exception:
        pass



def jvm_isolation_args(proxy: str = "", hide_device: bool = True) -> list:
    args = [
        "-Dfile.encoding=UTF-8",
        "-Duser.language=zh", "-Duser.country=CN",
        "-Djava.net.preferIPv4Stack=true",
        "-Dminecraft.launcher.brand=OMC", "-Dminecraft.launcher.version=1.7.66",
    ]
    if hide_device:
        args += [

            "-Duser.name=<player>",
            "-Djava.io.tmpdir=.",
            "-Dfml.earlyprogresswindow=false",
        ]
    if proxy:
        h, _, p = proxy.rpartition(":")
        args += ["-DsocksProxyHost=%s" % h, "-DsocksProxyPort=%s" % p,
                 "-DsocksProxyVersion=5"]
    return args



def audit(gdir: str) -> list:
    issues = []
    if os.path.isdir(os.path.join(gdir, "crash-reports")):
        issues.append("crash-reports/ 存在：崩溃报告含完整系统信息与路径")
    if os.path.isdir(os.path.join(gdir, "logs")):
        issues.append("logs/ 存在：latest.log 含启动参数、系统属性、mod 列表")
    uc = os.path.join(gdir, "usercache.json")
    if os.path.isfile(uc):
        try:
            n = len(json.load(open(uc, encoding="utf-8")))
            if n > 1:
                issues.append("usercache.json 记录了 %d 个账号（跨号关联证据）" % n)
        except Exception:
            pass
    for rel in ("logs/latest.log", "logs/debug.log"):
        p = os.path.join(gdir, rel)
        if os.path.isfile(p):
            txt = open(p, encoding="utf-8", errors="ignore").read()
            if hostname() and hostname() in txt:
                issues.append("%s 中出现主机名 %s" % (rel, hostname()))
            for pat, _ in LEAK_PATTERNS:
                if pat.search(txt):
                    issues.append("%s 中出现路径/MAC/盘符等本机特征" % rel)
                    break
    mods = os.path.join(gdir, "mods")
    if os.path.isdir(mods):
        names = sorted(os.listdir(mods))
        if any("voicechat" in n.lower() for n in names):
            issues.append("mods/ 含语音聊天 mod：会开 UDP 端口并带唯一 ID")
    return issues


if __name__ == "__main__":
    import sys
    root = sys.argv[1] if len(sys.argv) > 1 else "./profiles"
    print("hostname:", hostname())
    p = prepare_profile(root, "Demo_" + str(random.randint(1000, 9999)),
                        uuid_mode="random", template_dir="")
    print("profile:", json.dumps(p, ensure_ascii=False, indent=2))
    print("scrub:", scrub_gamedir(p["game_dir"]))
    print("audit:", audit(p["game_dir"]))
    print("jvm:", " ".join(jvm_isolation_args(p["proxy"])))
