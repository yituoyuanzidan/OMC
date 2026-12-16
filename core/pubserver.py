
import json
import os
import socket
import struct
import time

from . import config


REMOTE_URL = "https://yituoyuanzidan.github.io/omc-launcher-site4/public_server.json"
CACHE_NAME = "public_server.json"
DEFAULT_PORT = 25565

CONFIG_KEY = "public_server"



def split_addr(text):
    raw = (text or "").strip()
    if not raw:
        return None, 0
    raw = raw.replace("minecraft://", "").replace("http://", "").strip()
    if raw.endswith("/"):
        raw = raw[:-1]
    if ":" in raw:
        host, _, port_text = raw.rpartition(":")
        try:
            port = int(port_text)
        except Exception:
            return None, 0
        host = host.strip()
    else:
        host, port = raw, DEFAULT_PORT
    if not host:
        return None, 0
    if not (1 <= port <= 65535):
        return None, 0
    return host, port


def join_addr(host, port):
    if not host:
        return ""
    if int(port or DEFAULT_PORT) == DEFAULT_PORT:
        return host
    return "%s:%d" % (host, int(port))



def save(cfg, addr, name="", note=""):
    host, port = split_addr(addr)
    if not host:
        raise ValueError("地址格式不对，应该像 1.2.3.4:25565")
    data = {"addr": join_addr(host, port), "host": host, "port": port,
            "name": (name or "OMC 公共服").strip(), "note": (note or "").strip()}
    if cfg is not None:
        cfg.set(CONFIG_KEY, data)
        try:
            cfg.save()
        except Exception:
            pass
    _write_cache(data)
    return data


def _write_cache(data):
    path = _cache_path()
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def _cache_path():
    return os.path.join(config.app_dir(), CACHE_NAME)


def _read_cache():
    try:
        with open(_cache_path(), "r", encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) and d.get("addr") else None
    except Exception:
        return None


def _normalize(raw):
    if not isinstance(raw, dict):
        return None
    addr = raw.get("addr") or raw.get("address") or ""
    host, port = split_addr(addr)
    if not host:
        return None
    return {
        "addr": join_addr(host, port),
        "host": host,
        "port": port,
        "name": (raw.get("name") or "OMC 公共服").strip(),
        "note": (raw.get("note") or "").strip(),
    }


def load(cfg=None):
    d = _normalize(cfg.get(CONFIG_KEY) if cfg is not None else None)
    if d:
        return d
    d = _normalize(_read_cache())
    if d:
        return d
    return None


def fetch_remote(timeout=8):
    try:
        from . import http
        raw = http.fetch_json(REMOTE_URL, timeout=timeout)
    except Exception:
        return None
    d = _normalize(raw)
    if d:
        _write_cache(d)
    return d



def _varint(n):
    out = b""
    while True:
        b = n & 0x7F
        n >>= 7
        if n:
            out += bytes([b | 0x80])
        else:
            return out + bytes([b])


def _read_varint(sock, limit=5):
    num = 0
    for i in range(limit):
        b = sock.recv(1)
        if not b:
            raise RuntimeError("连接已断开")
        v = b[0]
        num |= (v & 0x7F) << (7 * i)
        if not v & 0x80:
            return num
    raise RuntimeError("数据格式不对")


def _mc_string(s):
    raw = s.encode("utf-8")
    return _varint(len(raw)) + raw


def _read_exact(sock, n):
    buf = b""
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            raise RuntimeError("连接已断开")
        buf += chunk
    return buf


def _motd_plain(motd):
    if motd is None:
        return ""
    if isinstance(motd, str):
        return motd
    if isinstance(motd, dict):
        parts = [motd.get("text") or ""]
        for extra in motd.get("extra") or []:
            parts.append(_motd_plain(extra))
        return "".join(parts)
    if isinstance(motd, list):
        return "".join(_motd_plain(x) for x in motd)
    return str(motd)


def _strip_mc_codes(text):
    out = []
    i = 0
    n = len(text or "")
    while i < n:
        ch = text[i]
        if ch == "§":
            i += 2
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def ping(host, port, timeout=3.0):
    result = {"online": False, "players": 0, "max_players": 0,
              "version": "", "motd": "", "latency_ms": 0, "error": ""}
    if not host:
        result["error"] = "没有地址"
        return result
    started = time.time()
    sock = None
    try:
        sock = socket.create_connection((host, int(port)), timeout=timeout)
        sock.settimeout(timeout)

        body = (_varint(0) + _varint(47) + _mc_string(host)
                + struct.pack(">H", int(port)) + _varint(1))
        sock.sendall(_varint(len(body)) + body)
        sock.sendall(_varint(1) + _varint(0))
        length = _read_varint(sock)
        packet = _read_exact(sock, length)

        idx = 0
        for i in range(5):
            v = packet[idx]
            idx += 1
            if not v & 0x80:
                break
        slen = 0
        for i in range(5):
            v = packet[idx]
            idx += 1
            slen |= (v & 0x7F) << (7 * i)
            if not v & 0x80:
                break
        data = json.loads(packet[idx:idx + slen].decode("utf-8", "replace"))
        players = data.get("players") or {}
        version = data.get("version") or {}
        result.update({
            "online": True,
            "players": int(players.get("online") or 0),
            "max_players": int(players.get("max") or 0),
            "version": str(version.get("name") or ""),
            "motd": _strip_mc_codes(_motd_plain(data.get("description"))).strip(),
            "latency_ms": int((time.time() - started) * 1000),
        })
    except Exception as e:
        result["error"] = str(e) or "连接失败"
    finally:
        try:
            if sock:
                sock.close()
        except Exception:
            pass
    return result


def status(cfg=None):
    info = load(cfg)
    if not info:
        return None, None
    return info, ping(info["host"], info["port"])


def share_text(info=None, cfg=None):
    info = info or load(cfg)
    if not info:
        return "公共服地址还没配置。"
    return ("OMC 公共服（不用注册任何平台）\n"
            "服务器地址：%s\n"
            "进入方式：启动器 → 联机 → 加入联机 → 加入公共服，"
            "或在 Minecraft 里「添加服务器」填上面这个地址。" % info["addr"])


def recommend_players():
    return {"vanilla": (15, 25), "light_mod": (6, 12), "heavy_mod": (3, 6)}
