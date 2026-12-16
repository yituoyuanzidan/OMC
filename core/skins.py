
import os
import shutil
import time

from .config import app_dir

PNG_SIG = b"\x89PNG\r\n\x1a\n"


def skins_dir():
    d = os.path.join(app_dir(), "skins")
    os.makedirs(d, exist_ok=True)
    return d


def list_skins():
    d = skins_dir()
    return sorted(f for f in os.listdir(d) if f.lower().endswith(".png"))


def skin_path(name):
    return os.path.join(skins_dir(), name)


def import_skin(path):
    with open(path, "rb") as f:
        if f.read(8) != PNG_SIG:
            raise RuntimeError("不是有效的 PNG 图片")
    base = os.path.basename(path)
    dest = os.path.join(skins_dir(), base)
    if os.path.exists(dest):
        stem, ext = os.path.splitext(base)
        dest = os.path.join(skins_dir(),
                            "%s_%d%s" % (stem, int(time.time()), ext))
    shutil.copy2(path, dest)
    return dest
