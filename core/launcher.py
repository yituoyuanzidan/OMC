
import json
import os
import re
import subprocess
import uuid

from . import platform_utils
from .downloader import _rules_allowed, _is_other_native
from .version_json import load_merged, json_path


CP_SEP = platform_utils.CP_SEP


def _local_path(p):
    try:
        return os.path.normpath(p)
    except Exception:
        return p


def _maven_path(name):
    parts = str(name or "").split(":")
    if len(parts) < 3:
        return ""
    group, artifact, version = parts[0], parts[1], parts[2]
    classifier = parts[3] if len(parts) >= 4 else ""
    fname = "%s-%s%s.jar" % (artifact, version,
                            ("-" + classifier) if classifier else "")
    return "%s/%s/%s/%s" % (group.replace(".", "/"), artifact, version, fname)


def _lib_path(lib):
    art = (lib.get("downloads") or {}).get("artifact") or {}
    path = art.get("path") or ""
    if path:
        return path
    return _maven_path(lib.get("name") or "")


def offline_account(username):
    return {
        "type": "offline",
        "name": username,
        "uuid": str(uuid.UUID(bytes=__import__("hashlib").md5(
            ("OfflinePlayer:" + username).encode("utf-8")).digest())),
        "mc_token": "0",
    }


def format_uuid(value):
    if "-" in value:
        return value
    return "%s-%s-%s-%s-%s" % (value[0:8], value[8:12], value[12:16],
                               value[16:20], value[20:32])


def _substitute(token, mapping):
    for k, v in mapping.items():
        token = token.replace("${%s}" % k, str(v))
    if "${" in token:
        token = re.sub(r"\${[^}]*}", "", token)
    return token


def _filter_args(args):
    result = []
    for item in args:
        if isinstance(item, str):
            result.append(item)
        elif isinstance(item, dict):
            if _rules_allowed(item.get("rules")):
                value = item.get("value")
                if isinstance(value, list):
                    result.extend(value)
                else:
                    result.append(value)
    return result


def join_arg(host, port, version_id=""):
    host = str(host or "").strip()
    try:
        port = int(port or 0)
    except Exception:
        return ""
    if not host or not (1 <= port <= 65535):
        return ""
    ok_chars = ("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
                "0123456789._-")
    if any(c not in ok_chars for c in host):
        return ""
    modern = False
    try:
        parts = str(version_id or "").split("-")[0].split(".")
        modern = (parts and parts[0].isdigit() and int(parts[0]) >= 1
                  and len(parts) > 1 and parts[1].isdigit()
                  and int(parts[1]) >= 20)
    except Exception:
        modern = False
    if modern:
        addr = host if port == 25565 else "%s:%d" % (host, port)
        return "--quickPlayMultiplayer " + addr
    return "--server %s --port %d" % (host, port)


def build_command(version_json_path, game_dir, java_path, memory_mb, account,
                  extra_jvm="", extra_game="", game_directory=None):
    if account is None:
        account = {"type": "offline", "name": "Player", "uuid": str(uuid.uuid4())}
    with open(version_json_path, "r", encoding="utf-8") as f:
        vj = json.load(f)

    version_id = vj["id"]


    if vj.get("inheritsFrom"):
        parent_id = vj["inheritsFrom"]
        if not os.path.exists(json_path(game_dir, parent_id)):



            raise RuntimeError(
                "这个版本依赖原版 %s，但 versions\\%s 里找不到它的 json。"
                "请先在下载页把原版 %s 装好，再重装这个加载器版本。"
                % (parent_id, parent_id, parent_id))
        vj, client_jar, natives_dir = load_merged(game_dir, version_id)
        version_id = vj["id"]
        if not vj.get("mainClass"):
            raise RuntimeError("加载器版本 %s 合并后没有 mainClass，版本文件不完整，请重新下载。" % version_id)
    else:
        natives_dir = os.path.join(game_dir, "versions", version_id, "natives")
        client_jar = os.path.join(game_dir, "versions", version_id, version_id + ".jar")
    if not vj.get("mainClass"):
        raise RuntimeError("版本 json 里没有 mainClass，这个版本文件不完整，请重新下载。")

    cp_items = []
    for lib in vj.get("libraries", []):
        if not _rules_allowed(lib.get("rules")):
            continue
        if _is_other_native(lib.get("name")):
            continue
        path = _lib_path(lib)
        if not path:
            continue
        cp_items.append(_local_path(
            os.path.join(game_dir, "libraries", path.replace("/", os.sep))))
    cp_items.append(_local_path(client_jar))
    classpath = CP_SEP.join(cp_items)

    is_msa = account.get("type") == "msa"


    if game_directory:

        game_directory = game_directory
    elif vj.get("_omcIsolated"):
        game_directory = os.path.dirname(os.path.abspath(version_json_path))
    else:
        game_directory = game_dir
    mapping = {
        "auth_player_name": account["name"],
        "version_name": version_id,
        "game_directory": _local_path(game_directory),
        "assets_root": _local_path(os.path.join(game_dir, "assets")),
        "game_assets": _local_path(os.path.join(game_dir, "assets", "virtual", "legacy")),
        "assets_index_name": vj.get("assets", version_id),
        "auth_uuid": format_uuid(account["uuid"]),
        "access_token": account.get("mc_token", "0"),
        "auth_xuid": account.get("xuid", "0"),
        "clientid": str(uuid.uuid4()),
        "user_type": "msa" if is_msa else "legacy",
        "version_type": vj.get("type", "release"),
        "user_properties": "{}",
        "natives_directory": _local_path(natives_dir),
        "library_directory": _local_path(os.path.join(game_dir, "libraries")),
        "classpath": classpath,


        "classpath_separator": CP_SEP,
        "auth_access_token": account.get("mc_token", "0"),
        "launcher_name": "simple-mc-launcher",
        "launcher_version": "1.0",
    }

    jvm_args = ["-Xmx%dM" % memory_mb]

    if "arguments" in vj and "jvm" in vj["arguments"]:
        jvm_args.extend(_filter_args(vj["arguments"]["jvm"]))
    else:
        jvm_args.extend(["-Djava.library.path=%s" % natives_dir, "-cp", classpath])

    if platform_utils.MACOS and not any("-XstartOnFirstThread" in a for a in jvm_args):
        jvm_args.insert(0, "-XstartOnFirstThread")
    if extra_jvm.strip():
        jvm_args.extend(extra_jvm.strip().split())

    if account.get("type") == "third_party":
        from .yggdrasil import injector_path
        jvm_args.append(
            "-javaagent:%s=%s" % (injector_path(), account["api_url"]))

    if "arguments" in vj and "game" in vj["arguments"]:
        game_args = _filter_args(vj["arguments"]["game"])
    else:
        game_args = vj["minecraftArguments"].split()

    parts = [java_path]
    for t in jvm_args + [vj["mainClass"]] + game_args:
        parts.append(_substitute(t, mapping))
    if extra_game.strip():
        parts.extend(extra_game.strip().split())
    return parts


def resolve_guard_proxy(account_name, explicit=""):
    v = (explicit or "").strip()
    if v:
        return self_proxy(v)
    try:
        from . import proxy_pool
        from .config import Config
        cfg = Config()
        fname = str(cfg.get("guard_proxy_file") or "").strip()
        if not fname:
            return ""
        if not os.path.isabs(fname):
            base = os.path.dirname(os.path.abspath(__file__))
            cand = os.path.join(os.path.dirname(base), fname)
            fname = cand if os.path.isfile(cand) else os.path.join(base, fname)
        return proxy_pool.resolve(account_name or "", file_path=fname)
    except Exception:
        return ""


def self_proxy(value):
    v = (value or "").strip()
    if not v or ":" not in v:
        return ""
    host, _, port = v.rpartition(":")
    if not host or not port.isdigit():
        return ""
    return "%s:%s" % (host, port)


def launch(version_json_path, game_dir, java_path, memory_mb, account, extra_jvm="",
           extra_game="", log_path=None, guard=True, guard_proxy="", game_directory=None):
    os.makedirs(game_dir, exist_ok=True)


    try:
        from .guard_session import recover_if_needed
        recover_if_needed(game_dir)
    except Exception:
        pass

    from .guard_session import GuardedSession
    proxy_addr = resolve_guard_proxy((account or {}).get("name", ""), guard_proxy)

    isolate = False
    try:
        from .config import Config
        c = Config().get("guard_isolate_gamedir")
        isolate = c is not False
    except Exception:
        pass

    with GuardedSession(game_dir, (account or {}).get("name", ""), enabled=guard,
                        proxy=proxy_addr, isolate_gamedir=isolate) as sess:
        account = sess.patched_account(account)
        extra_jvm = (str(extra_jvm or "") + " " + sess.extra_jvm()).strip()




        run_dir = game_dir
        cmd = build_command(version_json_path, run_dir, java_path, memory_mb,
                            account, extra_jvm, extra_game,
                            game_directory=game_directory)

        creationflags = platform_utils.no_window_flags()
        if log_path:


            if guard and sess.enabled:
                log_path = sess.session_log_path(os.path.basename(log_path))
            os.makedirs(os.path.dirname(log_path), exist_ok=True)
            handle = open(log_path, "w", encoding="utf-8", errors="replace")
            try:
                proc = subprocess.Popen(cmd, cwd=run_dir, stdout=handle,
                                        stderr=subprocess.STDOUT,
                                        creationflags=creationflags)
            finally:
                handle.close()
            proc.omc_log_path = log_path
        else:
            proc = subprocess.Popen(cmd, cwd=run_dir, creationflags=creationflags)


        sess.attach(proc)
    return proc


def required_java_major(version_json_path):
    try:
        with open(version_json_path, "r", encoding="utf-8") as f:
            vj = json.load(f)
        major = int((vj.get("javaVersion") or {}).get("majorVersion") or 0)
        if major:
            return major
        parent = vj.get("inheritsFrom")
        if parent:
            game_dir = os.path.dirname(os.path.dirname(os.path.dirname(
                version_json_path)))
            from .version_json import json_path
            ppath = json_path(game_dir, parent)
            if os.path.exists(ppath):
                return required_java_major(ppath)
        return 0
    except Exception:
        return 0


def check_ready(version_json_path, game_dir):
    from . import downloader
    version_id = os.path.basename(version_json_path)[:-5]
    return downloader.check_version(game_dir, version_id)
