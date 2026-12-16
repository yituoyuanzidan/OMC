
import glob
import os
import platform
import shutil
import struct
import subprocess
import sys

WINDOWS = os.name == "nt"
MACOS = sys.platform == "darwin"
LINUX = sys.platform.startswith("linux")


def _mojang_os_name():
    if WINDOWS:
        return "windows"
    if MACOS:
        return "osx"
    return "linux"


def _mojang_arch():
    machine = platform.machine().lower()
    if WINDOWS and struct.calcsize("P") * 8 == 32:
        return "x86"
    if machine in ("amd64", "x86_64", "x64"):
        return "x86_64"
    if machine in ("arm64", "aarch64"):
        return "arm64"
    return "x86"


OS_NAME = _mojang_os_name()
OS_ARCH = _mojang_arch()


NATIVE_EXT = ".dll" if WINDOWS else (".dylib" if MACOS else ".so")
NATIVE_EXTS = (".dll", ".so", ".dylib")


CP_SEP = ";" if WINDOWS else ":"



MIGRATED_MARK = ".omc_migrated"


def no_window_flags():
    if WINDOWS:
        return getattr(subprocess, "CREATE_NO_WINDOW", 0)
    return 0


def run_text(args, timeout=12):
    try:
        raw = subprocess.run(args, capture_output=True, timeout=timeout,
                             creationflags=no_window_flags()).stdout
    except Exception:
        return ""
    if not raw:
        return ""
    for enc in ("gbk", "utf-8", "mbcs"):
        try:
            return raw.decode(enc)
        except Exception:
            continue
    return raw.decode("utf-8", "replace")


def open_path(path):
    p = os.path.abspath(path)
    if not os.path.exists(p):
        return False
    try:
        if WINDOWS:
            os.startfile(p)
            return True
        if MACOS:
            subprocess.Popen(["open", p])
            return True
        opener = shutil.which("xdg-open")
        if opener:
            subprocess.Popen([opener, p])
            return True
    except Exception:
        return False
    return False


def data_dir():
    home = os.path.expanduser("~")
    legacy = os.path.join(home, ".simple_mc_launcher")
    if WINDOWS:
        d_dir = r"D:\OMCData"
        try:
            if os.path.isdir("D:\\"):




                if _is_link(legacy) or not os.path.isdir(legacy):
                    os.makedirs(d_dir, exist_ok=True)
                    return d_dir
        except Exception:
            pass
        return legacy
    if MACOS:

        try:
            os.makedirs(legacy, exist_ok=True)
        except Exception:
            pass
        return legacy
    try:
        os.makedirs(legacy, exist_ok=True)
    except Exception:
        pass
    return legacy


def _is_link(path):
    try:
        if os.path.islink(path):
            return True
        if WINDOWS:
            import ctypes
            attrs = ctypes.windll.kernel32.GetFileAttributesW(path)
            if attrs != -1 and (attrs & 0x400):
                return True
    except Exception:
        pass
    return False


def ensure_data_link():
    if not WINDOWS:
        return False, "只处理 Windows"
    home = os.path.expanduser("~")
    legacy = os.path.join(home, ".simple_mc_launcher")
    target = r"D:\OMCData"
    marker = os.path.join(target, MIGRATED_MARK)
    if not os.path.isdir("D:\\"):
        return False, "没有 D 盘"
    if _is_link(legacy):
        return True, "已经是联接"
    try:
        os.makedirs(target, exist_ok=True)
    except Exception as e:
        return False, "建不了 %s：%s" % (target, e)
    backup = legacy + "_old"
    moved = False
    if os.path.isdir(legacy):
        if os.path.isdir(backup):
            return False, "备份目录已存在：%s" % backup




        if not os.path.isfile(marker) and not _already_copied(legacy, target):
            try:
                for name in os.listdir(legacy):
                    src = os.path.join(legacy, name)
                    dst = os.path.join(target, name)
                    if os.path.isdir(src):
                        shutil.copytree(src, dst, dirs_exist_ok=True)
                    else:
                        shutil.copy2(src, dst)
            except Exception as e:
                return False, "搬迁失败：%s" % e


            if not _config_ok(legacy, target):
                return False, "配置没抄完整，下次启动再试"

        if not os.path.isfile(marker):
            try:
                with open(marker, "w", encoding="utf-8") as f:
                    f.write(str(int(__import__("time").time())))
            except Exception:
                pass
        try:
            os.rename(legacy, backup)
            moved = True
        except Exception as e:
            return False, "改名失败（有进程占着老目录）：%s" % e
    try:
        rc = subprocess.run(
            ["cmd", "/c", "mklink", "/J", legacy, target],
            capture_output=True, text=True, timeout=30,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if rc.returncode != 0 or not _is_link(legacy):
            raise RuntimeError((rc.stdout or "") + (rc.stderr or ""))
        return True, "已联接到 %s" % target
    except Exception as e:

        if moved:
            try:
                os.rename(backup, legacy)
            except Exception:
                pass
        return False, "建联接失败：%s" % e


def _dir_file_count(path):
    n = 0
    for root, _dirs, files in os.walk(path):
        n += len(files)
    return n


def _already_copied(legacy, target):
    try:
        if not _config_ok(legacy, target):
            return False
        return _dir_file_count(target) >= _dir_file_count(legacy)
    except Exception:
        return False


def _config_ok(legacy, target):
    src = os.path.join(legacy, "config.json")
    dst = os.path.join(target, "config.json")
    if not os.path.isfile(src):
        return True
    for _ in range(3):
        try:
            import json
            with open(dst, "r", encoding="utf-8") as f:
                json.load(f)
            return True
        except Exception:
            try:
                shutil.copy2(src, dst)
            except Exception:
                return False
            try:
                import json
                with open(dst, "r", encoding="utf-8") as f:
                    json.load(f)
                return True
            except Exception:
                continue
    return False


def font_family():
    if WINDOWS:
        return '"Segoe UI", "Microsoft YaHei UI", "Microsoft YaHei", sans-serif'
    if MACOS:
        return ('"Helvetica Neue", "PingFang SC", "Hiragino Sans GB", '
                '"STHeiti", sans-serif')
    return ('"Noto Sans CJK SC", "Source Han Sans SC", "WenQuanYi Micro Hei", '
            '"DejaVu Sans", sans-serif')


def font_families():
    out = []
    for part in font_family().split(","):
        name = part.strip().strip('"').strip("'")
        if not name or name in ("sans-serif", "serif", "monospace"):
            continue
        out.append(name)
    return out


def mono_family():
    if WINDOWS:
        return 'Consolas, "Cascadia Mono", monospace'
    if MACOS:
        return '"SF Mono", Menlo, Monaco, monospace'
    return '"DejaVu Sans Mono", "Noto Sans Mono", monospace'


def java_binary_name():
    return "java.exe" if WINDOWS else "java"


def java_search_dirs():
    home = os.path.expanduser("~")
    if WINDOWS:
        roots = [
            r"C:\Program Files\Java", r"C:\Program Files\Eclipse Adoptium",
            r"C:\Program Files\Microsoft", r"C:\Program Files\Zulu",
            r"C:\Program Files\Amazon Corretto", r"C:\Program Files\BellSoft",
            os.path.join(home, ".jdks"),
            os.path.join(home, "scoop", "apps"),
            r"D:\Java", r"D:\Program Files\Java",
        ]
    elif MACOS:
        roots = [
            "/Library/Java/JavaVirtualMachines",
            "/System/Library/Java/JavaVirtualMachines",
            os.path.join(home, "Library", "Java", "JavaVirtualMachines"),
            "/opt/homebrew/opt", "/usr/local/opt",
            os.path.join(home, ".jdks"),
        ]
    else:
        roots = [
            "/usr/lib/jvm", "/usr/java", "/opt/java", "/opt/jdk",
            "/usr/local/java", os.path.join(home, ".jdks"),
            os.path.join(home, ".sdkman", "candidates", "java"),
            os.path.join(home, ".local", "share", "jetbrains"),
        ]
    return [r for r in roots if os.path.isdir(r)]


def java_extra_candidates():
    found = []
    binname = java_binary_name()
    if MACOS:
        try:
            out = run_text(["/usr/libexec/java_home"], timeout=8).strip()
            if out:
                found.append(os.path.join(out, "bin", "java"))
        except Exception:
            pass
    for root in java_search_dirs():
        found.extend(glob.glob(os.path.join(root, "*", "bin", binname)))
        found.extend(glob.glob(os.path.join(root, "*", "*", "bin", binname)))
        found.extend(glob.glob(os.path.join(root, "*", "*", "*", "bin", binname)))

    try:
        jroot = os.path.join(data_dir(), "java")
        found.extend(glob.glob(os.path.join(jroot, "*", "bin", binname)))
        found.extend(glob.glob(os.path.join(jroot, "*", "*", "bin", binname)))
        found.extend(glob.glob(os.path.join(jroot, "*", "*", "*", "bin", binname)))
    except Exception:
        pass
    home = os.path.expanduser("~")
    found.extend(glob.glob(os.path.join(home, "*", "bin", binname)))
    found.extend(glob.glob(os.path.join(home, "*", "*", "bin", binname)))
    return found


_JAVA_PIDS_CACHE = {"t": 0.0, "pids": set()}


def java_pids(ttl=2.0):
    now = __import__("time").time()
    if _JAVA_PIDS_CACHE["pids"] and (now - _JAVA_PIDS_CACHE["t"]) < ttl:
        return set(_JAVA_PIDS_CACHE["pids"])
    pids = _java_pids_raw()
    _JAVA_PIDS_CACHE["pids"] = set(pids)
    _JAVA_PIDS_CACHE["t"] = now
    return pids


def _java_pids_raw():
    pids = set()
    if WINDOWS:
        for image in ("java.exe", "javaw.exe"):
            out = run_text(["tasklist", "/FI", "IMAGENAME eq " + image,
                            "/FO", "CSV", "/NH"])
            for line in out.splitlines():
                cols = [c.strip('"') for c in line.split(",")]
                if len(cols) >= 2 and cols[1].isdigit():
                    pids.add(int(cols[1]))
        return pids
    if MACOS:
        out = run_text(["ps", "-Ao", "pid=,comm="], timeout=10)
        for line in out.splitlines():
            parts = line.split(None, 1)
            if len(parts) == 2 and parts[0].isdigit():
                name = os.path.basename(parts[1].strip())
                if name.startswith("java"):
                    pids.add(int(parts[0]))
        return pids

    try:
        for pid_dir in os.listdir("/proc"):
            if not pid_dir.isdigit():
                continue
            try:
                with open("/proc/%s/comm" % pid_dir, "r", encoding="utf-8",
                          errors="ignore") as f:
                    comm = f.read().strip()
            except Exception:
                continue
            if comm.startswith("java"):
                pids.add(int(pid_dir))
    except Exception:
        pass
    return pids


def _parse_ss(out):
    result = {}
    for line in out.splitlines():
        if "LISTEN" not in line:
            continue
        tokens = line.split()
        if len(tokens) < 4:
            continue
        local = tokens[3]
        if ":" not in local:
            continue
        try:
            port = int(local.rsplit(":", 1)[1])
        except ValueError:
            continue
        pid = 0
        if "pid=" in line:
            frag = line.split("pid=", 1)[1]
            digits = ""
            for ch in frag:
                if ch.isdigit():
                    digits += ch
                else:
                    break
            if digits:
                pid = int(digits)
        result[port] = pid
    return result


def _parse_lsof(out):
    result = {}
    for line in out.splitlines():
        if "(LISTEN)" not in line:
            continue
        tokens = line.split()
        if len(tokens) < 2 or not tokens[1].isdigit():
            continue
        pid = int(tokens[1])
        local = ""
        for tk in tokens:
            if ":" in tk and "->" not in tk:
                local = tk
                break
        if not local:
            continue
        try:
            port = int(local.rsplit(":", 1)[1])
        except ValueError:
            continue
        result[port] = pid
    return result


def _proc_net_listen():
    result = {}
    for name in ("tcp", "tcp6"):
        path = "/proc/net/" + name
        try:
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                lines = f.readlines()[1:]
        except Exception:
            continue
        for line in lines:
            parts = line.split()
            if len(parts) < 4:
                continue
            if parts[3] != "0A":
                continue
            local = parts[1]
            if ":" not in local:
                continue
            try:
                port = int(local.rsplit(":", 1)[1], 16)
            except ValueError:
                continue
            result.setdefault(port, 0)
    return result


def listening_ports():
    if WINDOWS:
        result = {}
        out = run_text(["netstat", "-ano"], timeout=15)
        for line in out.splitlines():
            parts = line.split()
            if len(parts) < 5 or parts[3].upper() != "LISTENING":
                continue
            if not parts[0].upper().startswith("TCP"):
                continue
            local, pid = parts[1], parts[4]
            if not pid.isdigit() or ":" not in local:
                continue
            try:
                port = int(local.rsplit(":", 1)[1])
            except ValueError:
                continue
            result[port] = int(pid)
        return result
    if MACOS:
        out = run_text(["lsof", "-nP", "-iTCP", "-sTCP:LISTEN"], timeout=20)
        return _parse_lsof(out)
    ss = shutil.which("ss")
    if ss:
        out = run_text([ss, "-ltnp"], timeout=15)
        parsed = _parse_ss(out)
        if parsed:
            return parsed
    return _proc_net_listen()
