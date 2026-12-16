

from __future__ import annotations

import hashlib
import json
import os
import random
import shutil
import subprocess
import tempfile
import threading
import time
import uuid as _uuid


GUARD_DIRNAME = ".omc_guard"

SNAPSHOT_FILES = ["options.txt", "usercache.json", "launcher_profiles.json",
                  "launcher_accounts.json", "servers.dat"]

DISABLE_MOD_PATTERNS = ["voicechat", "voicechat-neoforge", "simplevoicechat"]

SESSION_JUNK_DIRS = ["crash-reports", "debug", ".mixin.out"]

SESSION_LOG_FILES = ["logs/latest.log", "logs/debug.log"]

SESSION_LOG_GRACE_SEC = 25.0

STALE_SESSION_SEC = 120.0

LOCK_TRUST_SEC = 12 * 3600

LOG4J_SILENT = """<?xml version="1.0" encoding="UTF-8"?>
<!-- OMC 会话加固：只输出到控制台，绝不落盘。
     落盘的日志会记录启动参数、系统属性、路径、mod 列表——跨号关联的第一证据。 -->
<Configuration status="OFF">
  <Appenders>
    <Console name="Console" target="SYSTEM_OUT">
      <PatternLayout pattern="%d{HH:mm:ss} [%t] %-5level %logger{36} - %msg%n"/>
    </Console>
  </Appenders>
  <Loggers>
    <Root level="info">
      <AppenderRef ref="Console"/>
    </Root>
  </Loggers>
</Configuration>
"""


def _now() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


def _read_opt(lines: list, key: str, default: str) -> str:
    for ln in lines:
        if ln.startswith(key + ":"):
            return ln.split(":", 1)[1]
    return default


def _short_path(path: str) -> str:
    try:
        if os.name != "nt" or " " not in path:
            return path
        import ctypes
        buf = ctypes.create_unicode_buffer(1024)
        n = ctypes.windll.kernel32.GetShortPathNameW(path, buf, 1024)
        if n and n < 1024:
            return buf.value
    except Exception:
        pass
    return path


def guard_base(game_dir: str) -> str:
    gd = os.path.normcase(os.path.abspath(game_dir))
    h = hashlib.sha1(gd.encode("utf-8", "ignore")).hexdigest()[:10]


    root = os.environ.get("LOCALAPPDATA") or ""
    temp_root = os.path.join(root, "Temp") if root and os.path.isdir(root) else tempfile.gettempdir()
    return _short_path(os.path.join(temp_root, "omc_guard", h))


def _pid_alive(pid) -> bool:
    try:
        pid = int(pid)
    except Exception:
        return False
    if pid <= 0:
        return False
    if os.name == "nt":
        try:
            import ctypes
            k = ctypes.windll.kernel32
            h = k.OpenProcess(0x1000, False, pid)
            if not h:
                return False
            try:
                code = ctypes.c_ulong()
                if k.GetExitCodeProcess(h, ctypes.byref(code)):
                    return code.value == 259
                return False
            finally:
                k.CloseHandle(h)
        except Exception:
            return False
    try:
        os.kill(pid, 0)
        return True
    except Exception:
        return False


def _read_json(path: str) -> dict:
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def prepare_isolated_gamedir(base_dir: str, account: str) -> str:
    import re
    tag = re.sub(r"[^0-9A-Za-z_.-]", "_", account or "default")[:24] or "default"
    iso = os.path.join(base_dir, "profiles", "iso_" + tag)
    os.makedirs(iso, exist_ok=True)

    share = ("saves", "resourcepacks", "shaderpacks", "mods", "config",
             "datapacks", "schematics")
    for name in share:
        src = os.path.join(base_dir, name)
        dst = os.path.join(iso, name)
        if os.path.isdir(src) and not os.path.exists(dst):
            subprocess.run(["cmd", "/c", "mklink", "/J", dst, src],
                           capture_output=True)


    for name in ("options.txt", "servers.dat"):
        src = os.path.join(base_dir, name)
        dst = os.path.join(iso, name)
        if os.path.isfile(src) and not os.path.exists(dst):
            try:
                shutil.copy2(src, dst)
            except Exception:
                pass
    return iso


def _restore_files(gd: str, session_dir: str, backup: dict) -> list:
    restored = []
    if not isinstance(backup, dict):
        return restored

    for name in ("usercache.json", "servers.dat"):
        if name in backup:
            p = os.path.join(gd, name)
            if os.path.isfile(p):
                try:
                    os.remove(p)
                except Exception:
                    pass
    for name, bak in backup.items():
        if name == "__mods__":
            continue
        if not bak or not os.path.isfile(bak):
            continue
        dst = os.path.join(gd, name)
        try:
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            os.replace(bak, dst)
            restored.append(name)
        except Exception:
            pass


    mods = backup.get("__mods__")
    if mods:
        try:
            names = json.loads(mods) if isinstance(mods, str) else list(mods)
        except Exception:
            names = []
        src_dir = os.path.join(session_dir, "disabled_mods")
        mods_dir = os.path.join(gd, "mods")
        os.makedirs(mods_dir, exist_ok=True)
        for fn in names:
            s = os.path.join(src_dir, fn)
            if os.path.exists(s):
                try:
                    shutil.move(s, os.path.join(mods_dir, fn))
                    restored.append("mods/" + fn)
                except Exception:
                    pass
        if os.path.isdir(src_dir) and not os.listdir(src_dir):
            shutil.rmtree(src_dir, ignore_errors=True)

    clean_session_junk(gd)
    return restored


def _cleanup_old_sessions(base: str, keep: str = "") -> None:
    now = time.time()
    try:
        for fn in os.listdir(base):
            p = os.path.join(base, fn)
            if not fn.startswith("s_") or not os.path.isdir(p) or p == keep:
                continue
            try:
                age = now - os.path.getmtime(p)
            except Exception:
                age = 0
            if age > STALE_SESSION_SEC:
                shutil.rmtree(p, ignore_errors=True)
    except Exception:
        pass


class GuardedSession:

    def __init__(self, game_dir: str, player_name: str = "", enabled: bool = True,
                 proxy: str = "", muzzle_mods: bool = True, silent_logs: bool = True,
                 isolate_gamedir: bool = False):
        self.game_dir = os.path.abspath(game_dir)
        self.player = player_name or "player"
        self.enabled = enabled
        self.proxy = proxy
        self.muzzle_mods = muzzle_mods
        self.silent_logs = silent_logs
        self.isolate_gamedir = isolate_gamedir
        self._iso_dir = ""
        self.base_dir = guard_base(self.game_dir)

        self.dir = os.path.join(self.base_dir, "s_" + _uuid.uuid4().hex[:10])
        self.backup_dir = os.path.join(self.dir, "backup")
        self.log_dir = os.path.join(self.dir, "logs")
        self.proc = None
        self.actions: list[str] = []
        self._snapped: dict[str, str] = {}
        self._restore_lock = threading.RLock()
        self._restored = False
        self._lock_path = os.path.join(self.base_dir, "active.lock")


    def __enter__(self):
        if not self.enabled:
            return self
        rec = recover_if_needed(self.game_dir)
        if rec.get("active"):
            raise RuntimeError("设备隔离会话仍在运行（另一个 OMC 游戏进程未退出），请先关闭它")
        if not self._acquire_lock():
            raise RuntimeError("设备隔离会话锁被占用，请稍后重试")
        try:
            os.makedirs(self.backup_dir, exist_ok=True)
            os.makedirs(self.log_dir, exist_ok=True)
            self._write_pending("preparing")
            self._snapshot()
            self._write_pending("applying")
            self._apply()
            self._write_pending("active")
        except Exception:
            self._restore()
            raise
        return self

    def __exit__(self, exc_type, exc, tb):
        if not self.enabled:
            return False

        if self.proc is not None and self.proc.poll() is None:
            return False
        self._restore()
        return False

    def isolated_gamedir(self) -> str:
        if not self.enabled or not self.isolate_gamedir:
            return self.game_dir
        if self._iso_dir:
            return self._iso_dir
        try:
            self._iso_dir = prepare_isolated_gamedir(self.game_dir, self.player)
            self.actions.append("独立游戏目录：%s" % self._iso_dir)
        except Exception:
            self._iso_dir = self.game_dir
        return self._iso_dir

    def session_log_path(self, log_name: str) -> str:
        name = os.path.basename(log_name or "mc.log")
        os.makedirs(self.log_dir, exist_ok=True)
        return os.path.join(self.log_dir, name)

    def attach(self, proc) -> None:
        self.proc = proc
        import threading

        def _watch():
            try:
                proc.wait()
            except Exception:
                pass
            self._restore()

        t = threading.Thread(target=_watch, name="omc-guard-restore", daemon=True)
        t.start()


    def _acquire_lock(self) -> bool:
        try:
            os.makedirs(self.base_dir, exist_ok=True)
            fd = os.open(self._lock_path,
                         os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except Exception:
            return False
        try:
            data = {"pid": os.getpid(), "session_dir": self.dir,
                    "time": time.time()}
            os.write(fd, json.dumps(data).encode("utf-8"))
        finally:
            os.close(fd)
        return True

    def _release_lock(self) -> None:
        try:
            if os.path.isfile(self._lock_path):
                info = _read_json(self._lock_path)
                if not info or info.get("session_dir") == self.dir:
                    os.remove(self._lock_path)
        except Exception:
            pass

    def _write_pending(self, state: str) -> None:
        try:
            os.makedirs(self.base_dir, exist_ok=True)
            with open(os.path.join(self.base_dir, "pending.json"), "w",
                      encoding="utf-8") as f:
                json.dump({"state": state, "time": _now(),
                           "gamedir": self.game_dir,
                           "session_dir": self.dir,
                           "backup": self._snapped},
                          f, ensure_ascii=False)
        except Exception:
            pass

    def _clear_pending(self) -> None:
        p = os.path.join(self.base_dir, "pending.json")
        try:
            if os.path.isfile(p):
                info = _read_json(p)
                if not info or info.get("session_dir") == self.dir:
                    os.remove(p)
        except Exception:
            pass


    def _snapshot(self) -> None:
        for name in SNAPSHOT_FILES:
            src = os.path.join(self.game_dir, name)
            if os.path.isfile(src):
                dst = os.path.join(self.backup_dir, name)
                shutil.copy2(src, dst)
                self._snapped[name] = dst

                self._write_pending("applying")
                self.actions.append(f"快照 {name}")

        mods_dir = os.path.join(self.game_dir, "mods")
        if self.muzzle_mods and os.path.isdir(mods_dir):
            moved = []
            for fn in os.listdir(mods_dir):
                if any(p in fn.lower() for p in DISABLE_MOD_PATTERNS):
                    src = os.path.join(mods_dir, fn)
                    dst_dir = os.path.join(self.dir, "disabled_mods")
                    os.makedirs(dst_dir, exist_ok=True)
                    shutil.move(src, os.path.join(dst_dir, fn))
                    moved.append(fn)

                    self._snapped["__mods__"] = json.dumps(moved, ensure_ascii=False)
                    self._write_pending("applying")
            if moved:
                self.actions.append(f"临时移走 {len(moved)} 个语音 mod")

    def _restore(self) -> None:
        if not self.enabled:
            return
        with self._restore_lock:
            if self._restored:
                return
            self._restored = True
            try:
                _restore_files(self.game_dir, self.dir, self._snapped)
                self._clear_pending()
            finally:

                for sub in ("backup", "tmp", "disabled_mods",
                            "log4j2-silent.xml"):
                    p = os.path.join(self.dir, sub)
                    try:
                        if os.path.isdir(p):
                            shutil.rmtree(p, ignore_errors=True)
                        elif os.path.isfile(p):
                            os.remove(p)
                    except Exception:
                        pass
                self._release_lock()
                self._schedule_session_cleanup()

    def _schedule_session_cleanup(self) -> None:
        d = self.dir

        def _clean():
            try:
                shutil.rmtree(d, ignore_errors=True)
            except Exception:
                pass

        t = threading.Timer(SESSION_LOG_GRACE_SEC, _clean)
        t.daemon = True
        t.start()


    def _apply(self) -> None:
        gd = self.game_dir



        clean_session_junk(gd)


        if self.silent_logs:
            cfg = os.path.join(self.dir, "log4j2-silent.xml")
            with open(cfg, "w", encoding="utf-8") as f:
                f.write(LOG4J_SILENT)
            self.actions.append("日志改为只输出控制台（不落盘）")


        opt = os.path.join(gd, "options.txt")
        if os.path.isfile(opt):
            with open(opt, encoding="utf-8", errors="ignore") as f:
                lines = f.read().splitlines()
            rnd = random.Random("%s-%d" % (self.player, int(time.time()) % 100000))
            repl = {
                "mouseSensitivity": "%.3f" % rnd.uniform(0.40, 0.62),
                "fov": str(rnd.randint(68, 78)),
                "guiScale": str(rnd.choice([2, 3])),
            }
            out, seen = [], set()
            for ln in lines:
                k = ln.split(":", 1)[0]
                if k in repl:
                    out.append("%s:%s" % (k, repl[k]))
                    seen.add(k)
                else:
                    out.append(ln)
            for k, v in repl.items():
                if k not in seen:
                    out.append("%s:%s" % (k, v))
            with open(opt, "w", encoding="utf-8") as f:
                f.write("\n".join(out) + "\n")
            self.actions.append("options 随机化 sensitivity/fov/guiScale")


        uc = os.path.join(gd, "usercache.json")
        if os.path.isfile(uc):
            with open(uc, "w", encoding="utf-8") as f:
                f.write("[]")
            self.actions.append("usercache 清空")



        sd = os.path.join(gd, "servers.dat")
        if os.path.isfile(sd):
            with open(sd, "wb") as f:
                f.write(b"")
            self.actions.append("servers.dat 清空（退出还原）")


        la = os.path.join(gd, "launcher_accounts.json")
        if os.path.isfile(la):
            try:
                with open(la, encoding="utf-8") as f:
                    d = json.load(f) or {}
                for k in ("clientToken", "activeAccountLocalId", "mojangClientToken"):
                    d.pop(k, None)
                if isinstance(d.get("accounts"), dict):
                    for acc in d["accounts"].values():
                        if isinstance(acc, dict):
                            acc.pop("accessToken", None)
                            acc.pop("remoteId", None)
                with open(la, "w", encoding="utf-8") as f:
                    json.dump(d, f, ensure_ascii=False)
                self.actions.append("账户令牌已清洗")
            except Exception:
                pass


        try:
            from .device_guard import audit
            issues = audit(gd)
            for it in issues:
                self.actions.append("体检：%s" % it)
        except Exception:
            pass


        now = time.time()
        for name in SNAPSHOT_FILES:
            p = os.path.join(gd, name)
            if os.path.isfile(p):
                try:
                    os.utime(p, (now, now))
                except Exception:
                    pass


    def patched_account(self, account: dict) -> dict:
        if not self.enabled:
            return account
        acc = dict(account or {})
        acc["uuid"] = str(_uuid.uuid4())
        self.actions.append("UUID 每次启动随机")
        return acc

    def extra_jvm(self) -> str:
        if not self.enabled:
            return ""
        parts = [
            "-Dfile.encoding=UTF-8",
            "-Duser.language=zh", "-Duser.country=CN",
            "-Djava.net.preferIPv4Stack=true",
            "-Duser.name=%s" % self.player,
            "-Djava.io.tmpdir=%s" % os.path.join(self.dir, "tmp"),
            "-Dminecraft.launcher.brand=OMC",
        ]
        if self.silent_logs:
            parts.append("-Dlog4j2.configurationFile=%s" %
                         os.path.join(self.dir, "log4j2-silent.xml"))
        proxy = self._valid_proxy()
        if proxy:
            host, _, port = proxy.rpartition(":")
            parts += ["-DsocksProxyHost=%s" % host, "-DsocksProxyPort=%s" % port,
                      "-DsocksProxyVersion=5"]
        os.makedirs(os.path.join(self.dir, "tmp"), exist_ok=True)
        return " ".join(parts)

    def _valid_proxy(self) -> str:
        v = (self.proxy or "").strip()
        if "@" in v:
            v = v.rsplit("@", 1)[1]
        if ":" not in v:
            return ""
        host, _, port = v.rpartition(":")
        if not host or not port.isdigit() or not (0 < int(port) < 65536):
            return ""
        return "%s:%s" % (host, port)


def recover_if_needed(game_dir: str) -> dict:
    gd = os.path.abspath(game_dir)
    base = guard_base(gd)
    pending = os.path.join(base, "pending.json")
    lock = os.path.join(base, "active.lock")


    legacy = os.path.join(gd, GUARD_DIRNAME)
    legacy_pending = os.path.join(legacy, "pending.json")

    active = False
    if os.path.isfile(lock):
        lk = _read_json(lock)
        age = time.time() - float(lk.get("time") or 0)
        if lk.get("pid") and _pid_alive(lk.get("pid")) and 0 <= age < LOCK_TRUST_SEC:
            active = True
        else:
            try:
                os.remove(lock)
            except Exception:
                pass
    if active:
        return {"recovered": False, "active": True, "restored": []}

    restored: list = []
    did_recover = False
    if os.path.isfile(pending):
        info = _read_json(pending)
        sdir = info.get("session_dir") or ""
        if sdir and os.path.isdir(sdir):
            restored = _restore_files(gd, sdir, info.get("backup") or {})
            did_recover = True
        try:
            os.remove(pending)
        except Exception:
            pass
        if sdir and os.path.isdir(sdir) and sdir != legacy:
            shutil.rmtree(sdir, ignore_errors=True)
        state = info.get("state")
    else:
        state = None

    if os.path.isfile(legacy_pending):
        info = _read_json(legacy_pending)
        restored = _restore_files(gd, legacy, info.get("backup") or {})
        did_recover = True
        state = info.get("state")
        try:
            os.remove(legacy_pending)
        except Exception:
            pass


    if os.path.isdir(legacy):
        shutil.rmtree(legacy, ignore_errors=True)

    _cleanup_old_sessions(base)
    return {"recovered": did_recover, "active": False, "state": state,
            "restored": restored}


def clean_session_junk(game_dir: str) -> list:
    import glob
    removed = []
    gd = os.path.abspath(game_dir)
    for junk in SESSION_JUNK_DIRS:
        d = os.path.join(gd, junk)
        if os.path.isdir(d):
            shutil.rmtree(d, ignore_errors=True)
            removed.append(junk)
    for fn in SESSION_LOG_FILES:
        p = os.path.join(gd, fn.replace("/", os.sep))
        if os.path.isfile(p):
            try:
                os.remove(p)
                removed.append(fn)
            except Exception:
                pass
    patterns = [os.path.join(gd, "logs", "*.log.gz"),
                os.path.join(gd, "logs", "simplemc-*.log"),
                os.path.join(gd, "hs_err_pid*.log"),
                os.path.join(gd, "replay_pid*.log")]
    for pat in patterns:
        for p in glob.glob(pat):
            try:
                os.remove(p)
                removed.append(os.path.relpath(p, gd))
            except Exception:
                pass
    return removed
