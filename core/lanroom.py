import json
import os
import socket
import threading
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

META_PORTS = 3
UA = "OMC-Launcher"
MAX_JSON = 64 * 1024
MAX_COVER = 8 * 1024 * 1024


def _port_free(port):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind(("0.0.0.0", port))
        return True
    except OSError:
        return False
    finally:
        s.close()


def _http_get(url, timeout, limit):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = resp.read(limit)
    return data


def fetch_meta(ip, port, timeout=0.7):
    for i in range(META_PORTS):
        try:
            raw = _http_get("http://%s:%d/room.json" % (ip, port + 1 + i),
                            timeout, MAX_JSON)
            meta = json.loads(raw.decode("utf-8", "replace"))
            if isinstance(meta, dict):
                meta["meta_port"] = port + 1 + i
                return meta
        except Exception:
            continue
    return None


def fetch_cover(ip, port, timeout=1.2, meta_port=None):
    ports = [meta_port] if meta_port else []
    ports += [port + 1 + i for i in range(META_PORTS)]
    for p in ports:
        try:
            return _http_get("http://%s:%d/cover" % (ip, p), timeout, MAX_COVER)
        except Exception:
            continue
    return None


class RoomMetaServer(object):

    def __init__(self, base_port, provider, cover):
        self.base_port = base_port
        self.provider = provider
        self.cover = cover
        self.httpd = None
        self.thread = None
        self.port = None

    def _handler(self):
        server = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _send(self, code, body, ctype):
                try:
                    self.send_response(code)
                    self.send_header("Content-Type", ctype)
                    self.send_header("Content-Length", str(len(body)))
                    self.send_header("Cache-Control", "no-cache")
                    self.end_headers()
                    self.wfile.write(body)
                except Exception:
                    pass

            def do_GET(self):
                path = self.path.split("?")[0]
                if path == "/room.json":
                    try:
                        meta = server.provider() or {}
                    except Exception:
                        meta = {}
                    body = json.dumps(meta, ensure_ascii=False).encode("utf-8")
                    self._send(200, body, "application/json; charset=utf-8")
                    return
                if path == "/cover":
                    try:
                        data = server.cover() if server.cover else None
                    except Exception:
                        data = None
                    if not data:
                        self._send(404, b"", "text/plain")
                        return
                    self._send(200, data, "image/png")
                    return
                self._send(404, b"", "text/plain")

        return Handler

    def start(self):
        for i in range(META_PORTS):
            port = self.base_port + 1 + i
            if not _port_free(port):
                continue
            try:
                self.httpd = ThreadingHTTPServer(("0.0.0.0", port),
                                                 self._handler())
            except Exception:
                self.httpd = None
                continue
            self.port = port
            self.thread = threading.Thread(target=self.httpd.serve_forever,
                                           kwargs={"poll_interval": 0.3})
            self.thread.daemon = True
            self.thread.start()
            return port
        return None

    def stop(self):
        h = self.httpd
        self.httpd = None
        self.thread = None
        self.port = None
        if h is None:
            return
        def _close():
            try:
                h.shutdown()
            except Exception:
                pass
            try:
                h.server_close()
            except Exception:
                pass
        try:
            threading.Thread(target=_close, daemon=True).start()
        except Exception:
            try:
                h.server_close()
            except Exception:
                pass


def load_cover(path):
    try:
        with open(path, "rb") as f:
            return f.read()
    except Exception:
        return None


def save_cover(path, data):
    with open(path, "wb") as f:
        f.write(data)
        return True
