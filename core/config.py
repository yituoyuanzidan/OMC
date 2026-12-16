
import glob
import json
import os
import shutil
import time

DEFAULT_CONFIG = {
    "username": "Player",
    "java_path": "",
    "java_auto": True,
    "game_dir": "",
    "memory_mb": 4096,
    "mirror": "official",
    "account_mode": "offline",
    "last_version": "",
    "extra_jvm_args": "",
    "language": "zh_CN",
    "background_image": "",
    "auto_backup": True,
    "backup_keep": 5,
    "jvm_template": "none",
    "multi_instance": False,
    "minimize_to_tray": False,
    "device_guard": True,
    "guard_proxy": "",
    "guard_proxy_file": "proxies.txt",
    "tts_backend": "auto",
    "theme": "sky",
    "guard_isolate_gamedir": False,
    "bugland_nick": "",
    "bugland_email": "",
    "bugland_code": "",
    "bugland_phone": "",
    "ai_provider": "qwen",
}

VERSION_KEY = "_app_version"
KEEP_BACKUPS = 8


def app_dir():
    from . import platform_utils
    return platform_utils.data_dir()


def default_game_dir():
    from . import platform_utils
    d_mc = r"D:\MC"
    if platform_utils.WINDOWS and os.path.isdir("D:\\"):
        try:
            os.makedirs(d_mc, exist_ok=True)
            return d_mc
        except Exception:
            pass
    if platform_utils.MACOS:
        official = os.path.join(os.path.expanduser("~"), "Library",
                                "Application Support", "minecraft")
        if os.path.isdir(official):
            return official
    return os.path.join(os.path.expanduser("~"), ".minecraft")


CONFIG_PATH = os.path.join(app_dir(), "config.json")
BAK_PATH = CONFIG_PATH + ".bak"
BACKUP_DIR = os.path.join(app_dir(), "config_backups")


def _load_json(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            d = json.load(f)
    except Exception:
        return None
    return d if isinstance(d, dict) else None


def current_version():
    try:
        from . import update
        return str(update.VERSION or "")
    except Exception:
        return ""


def list_backups():
    try:
        items = glob.glob(os.path.join(BACKUP_DIR, "config-*.json"))
    except Exception:
        return []
    paths = [p for p in items if os.path.isfile(p)]
    paths.sort(key=lambda p: -os.path.getmtime(p))
    return paths


def _trim_backups():
    for p in list_backups()[KEEP_BACKUPS:]:
        try:
            os.remove(p)
        except Exception:
            pass


class Config(object):
    def __init__(self, version=""):
        self.data = dict(DEFAULT_CONFIG)
        self.recovered = ""
        self.snapshot = ""
        self._dirty = False
        raw = None
        if os.path.exists(CONFIG_PATH):
            raw = _load_json(CONFIG_PATH)
            if raw is None:

                bak = _load_json(BAK_PATH)
                if bak is not None:
                    raw, self.recovered = bak, BAK_PATH
                else:
                    for p in list_backups():
                        d = _load_json(p)
                        if d is not None:
                            raw, self.recovered = d, p
                            break
        if raw:
            self.data.update(raw)
        if not self.data.get("game_dir"):

            self.data["game_dir"] = default_game_dir()


        ver = version or current_version()
        if os.path.exists(CONFIG_PATH) and raw is not None:
            old = str(self.data.get(VERSION_KEY) or "")
            if ver and old != ver:
                self.snapshot = self._snapshot(old or "旧版")
                self.data[VERSION_KEY] = ver
                try:
                    self.save()
                except Exception:
                    pass


    def get(self, key):
        return self.data.get(key)

    def set(self, key, value):
        self.data[key] = value



        self._dirty = True

    def dirty(self):
        return bool(self._dirty)

    def flush(self):
        if not self._dirty:
            return False
        try:
            self.save()
            return True
        except Exception:
            return False

    def save(self):
        folder = os.path.dirname(CONFIG_PATH)
        try:
            os.makedirs(folder, exist_ok=True)
        except Exception:
            pass
        tmp = CONFIG_PATH + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.data, f, ensure_ascii=False, indent=2, default=str)
            f.flush()
            try:
                os.fsync(f.fileno())
            except Exception:
                pass

        try:
            if _load_json(CONFIG_PATH) is not None:
                shutil.copy2(CONFIG_PATH, BAK_PATH)
        except Exception:
            pass
        os.replace(tmp, CONFIG_PATH)
        self._dirty = False


    def _snapshot(self, tag=""):
        if not os.path.exists(CONFIG_PATH):
            return ""
        try:
            os.makedirs(BACKUP_DIR, exist_ok=True)
            name = "config-%s-%s.json" % (
                (tag or "backup").replace(" ", ""),
                time.strftime("%Y%m%d-%H%M%S"))
            dst = os.path.join(BACKUP_DIR, name)
            shutil.copy2(CONFIG_PATH, dst)
            _trim_backups()
            return dst
        except Exception:
            return ""

    def backup(self, tag="manual"):
        return self._snapshot(tag)

    def restore(self, path):
        d = _load_json(path)
        if d is None:
            return False
        keep = self.data.get(VERSION_KEY)
        self.data = dict(DEFAULT_CONFIG)
        self.data.update(d)
        if keep:
            self.data[VERSION_KEY] = keep
        if not self.data.get("game_dir"):
            self.data["game_dir"] = os.path.join(os.path.expanduser("~"),
                                                 ".minecraft")
        self.save()
        return True
