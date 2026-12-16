
from __future__ import annotations

import os
import socket
import time
import zlib

DEFAULT_SCHEME = "socks5"


def parse_line(line: str) -> str:
    s = (line or "").strip()
    if not s or s.startswith("#"):
        return ""
    if "://" in s:
        s = s.split("://", 1)[1]
    if "@" in s:
        s = s.rsplit("@", 1)[1]
    s = s.strip("/")
    host, _, port = s.rpartition(":")
    if not host or not port.isdigit():
        return ""
    port_i = int(port)
    if not (0 < port_i < 65536):
        return ""
    return "%s:%s" % (host, port)


def parse_line_auth(line: str) -> dict:
    s = (line or "").strip()
    scheme = DEFAULT_SCHEME
    if "://" in s:
        scheme, s = s.split("://", 1)
    user = pw = ""
    if "@" in s:
        cred, s = s.rsplit("@", 1)
        if ":" in cred:
            user, _, pw = cred.partition(":")
        else:
            user = cred
    host, _, port = s.rpartition(":")
    return {"scheme": scheme.lower(), "host": host, "port": port,
            "user": user, "pass": pw, "addr": "%s:%s" % (host, port)}


def load(path: str) -> list:
    if not path or not os.path.isfile(path):
        return []
    out, seen = [], set()
    try:
        for line in open(path, encoding="utf-8", errors="ignore"):
            addr = parse_line(line)
            if addr and addr not in seen:
                seen.add(addr)
                out.append(addr)
    except Exception:
        return []
    return out


def probe(addr: str, timeout: float = 0.8) -> bool:
    host, _, port = addr.rpartition(":")
    try:
        with socket.create_connection((host, int(port)), timeout=timeout):
            return True
    except Exception:
        return False


class Pool:
    def __init__(self, proxies: list, *, check: bool = False, timeout: float = 0.8):
        self.all = list(proxies)
        self.proxies = [p for p in self.all if probe(p, timeout)] if check else list(self.all)
        self._assigned: dict[str, str] = {}
        self._stamp: dict[str, float] = {}

    def __len__(self) -> int:
        return len(self.proxies)

    def pick(self, account: str, *, rotate_after: float = 0.0) -> str:
        if not self.proxies:
            return ""
        key = (account or "default").strip().lower()
        now = time.time()

        if key in self._assigned:
            if not rotate_after or (now - self._stamp.get(key, 0)) < rotate_after:
                return self._assigned[key]


        used = {v for k, v in self._assigned.items() if k != key}
        free = [p for p in self.proxies if p not in used] or self.proxies
        idx = zlib.crc32(key.encode("utf-8")) % len(free)
        addr = free[idx]

        self._assigned[key] = addr
        self._stamp[key] = now
        return addr

    def release(self, account: str) -> None:
        self._assigned.pop((account or "").strip().lower(), None)
        self._stamp.pop((account or "").strip().lower(), None)

    def snapshot(self) -> dict:
        return dict(self._assigned)


_CACHE: dict[tuple, Pool] = {}


def get_pool(path: str, *, check: bool = False) -> Pool:
    if not path or not os.path.isfile(path):
        return Pool([])
    try:
        st = os.stat(path)
        sig = (os.path.normpath(path), int(st.st_mtime), st.st_size, bool(check))
    except Exception:
        sig = (path, 0, 0, bool(check))
    if sig not in _CACHE:
        _CACHE[sig] = Pool(load(path), check=check)
    return _CACHE[sig]


def resolve(account: str, *, file_path: str = "", fallback: str = "") -> str:
    if file_path:
        addr = get_pool(file_path).pick(account)
        if addr:
            return addr
    return (fallback or "").strip()


if __name__ == "__main__":
    import sys
    p = sys.argv[1] if len(sys.argv) > 1 else ""
    pl = get_pool(p)
    print("载入代理:", len(pl), pl.proxies[:5])
    for name in ("BJD_aaa", "BJD_bbb", "BJD_ccc", "BJD_aaa"):
        print(f"  {name:<10} -> {pl.pick(name)}")
    print("一致性：BJD_aaa 两次结果相同 =", pl.pick("BJD_aaa") == pl.pick("BJD_aaa"))
