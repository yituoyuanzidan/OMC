import os
import shutil

from . import platform_utils


def shaderpacks_dir(game_dir):
    return os.path.join(game_dir or "", "shaderpacks")


def _fmt_size(n):
    if n >= 1024 * 1024:
        return "%.1f MB" % (n / 1024.0 / 1024.0)
    if n >= 1024:
        return "%d KB" % (n // 1024)
    return "%d B" % n


def list_shaderpacks(game_dir):
    d = shaderpacks_dir(game_dir)
    out = []
    if not os.path.isdir(d):
        return out
    for name in sorted(os.listdir(d)):
        p = os.path.join(d, name)
        if os.path.isdir(p):
            if os.path.isdir(os.path.join(p, "shaders")):
                out.append({"name": name, "path": p, "is_dir": True,
                            "size_text": "文件夹", "icon": b""})
        elif name.lower().endswith(".zip"):
            try:
                size = os.path.getsize(p)
            except OSError:
                size = 0
            out.append({"name": name[:-4], "path": p, "is_dir": False,
                        "size_text": _fmt_size(size), "icon": b""})
    return out


def install_file(path, game_dir, log=None):
    d = shaderpacks_dir(game_dir)
    os.makedirs(d, exist_ok=True)
    name = os.path.basename(path.rstrip("\\/"))
    dest = os.path.join(d, name)
    if os.path.abspath(path) == os.path.abspath(dest):
        return dest
    if os.path.isdir(path):
        shutil.copytree(path, dest, dirs_exist_ok=True)
    else:
        shutil.copy2(path, dest)
    if log:
        log("光影已安装：" + os.path.basename(dest))
    return dest


def remove_shaderpack(path, log=None):
    try:
        if os.path.isdir(path):
            shutil.rmtree(path)
        elif os.path.exists(path):
            os.remove(path)
        if log:
            log("已移除光影：" + os.path.basename(path))
        return True
    except OSError as e:
        if log:
            log("移除失败：" + str(e))
        return False


def open_dir(game_dir):
    d = shaderpacks_dir(game_dir)
    os.makedirs(d, exist_ok=True)
    platform_utils.open_path(d)
