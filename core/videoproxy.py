
import http.server
import re
import socket
import socketserver
import threading
import urllib.parse
import urllib.request









_CHUNK = 8 * 1024 * 1024

_BUF = 256 * 1024

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")




VR_UA = ("com.google.android.apps.youtube.vr.oculus/1.60.19 "
         "(Linux; U; Android 12L; eureka-user Build/SQ3A.220605.009.A1) gzip")


def _ref_for(url):
    host = urllib.parse.urlsplit(url).netloc.lower()
    if "bilivideo" in host or "bilibili" in host:
        return "https://www.bilibili.com/"
    if "hdslb" in host:
        return "https://www.bilibili.com/"
    if "googlevideo" in host or "youtube" in host:
        return "https://www.youtube.com/"
    return ""


def _ua_for(url):
    host = urllib.parse.urlsplit(url).netloc.lower()
    if "googlevideo" in host or "youtube" in host:
        return VR_UA
    return UA


class _Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def setup(self):


        super().setup()
        try:
            self.connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        except Exception:
            pass

    def log_message(self, *a):
        pass

    def _target(self):
        q = urllib.parse.urlsplit(self.path).query
        params = urllib.parse.parse_qs(q)
        u = (params.get("u") or [""])[0]
        if not u:
            return ""

        if not u.startswith("http"):
            u = urllib.parse.unquote(u)
        return u

    def _up(self, target, start, end):
        headers = {"User-Agent": _ua_for(target), "Accept": "*/*",
                   "Accept-Encoding": "identity",
                   "Range": "bytes=%d-%d" % (start, end)}
        ref = _ref_for(target)
        if ref:
            headers["Referer"] = ref
            headers["Origin"] = ref.rstrip("/")
        req = urllib.request.Request(target, headers=headers)
        op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        return op.open(req, timeout=20)

    def _relay_one(self, r, head_only=False):
        status = getattr(r, "status", 200)
        self.send_response(status)
        for k in ("Content-Type", "Content-Length", "Content-Range",
                  "Accept-Ranges", "Last-Modified"):
            v = r.headers.get(k)
            if v:
                self.send_header(k, v)
        if not r.headers.get("Content-Type"):
            self.send_header("Content-Type", "video/mp4")
        self.send_header("Connection", "close")
        self.end_headers()
        if head_only:
            return
        while True:
            chunk = r.read(_BUF)
            if not chunk:
                break
            self.wfile.write(chunk)

    def _stream_chunked(self, target, start, total, head_only=False,
                        ranged=False):
        ctype, lastmod = "video/mp4", None
        try:
            probe = self._up(target, start, min(start + 1023, total - 1))
            ctype = probe.headers.get("Content-Type") or ctype
            lastmod = probe.headers.get("Last-Modified")
            probe.close()
        except Exception:
            pass
        self.send_response(206 if ranged else 200)
        self.send_header("Content-Type", ctype)
        if lastmod:
            self.send_header("Last-Modified", lastmod)
        self.send_header("Accept-Ranges", "bytes")
        if ranged:
            self.send_header("Content-Range",
                             "bytes %d-%d/%d" % (start, total - 1, total))
        self.send_header("Content-Length", str(max(0, total - start)))
        self.send_header("Connection", "close")
        self.end_headers()
        if head_only:
            return




        import queue as _queue
        q = _queue.Queue(maxsize=96)
        _STOP = object()
        stop = threading.Event()

        def _produce():
            pos = start
            try:
                while pos < total and not stop.is_set():
                    stop_p = min(pos + _CHUNK - 1, total - 1)
                    r = self._up(target, pos, stop_p)
                    try:
                        while not stop.is_set():
                            chunk = r.read(_BUF)
                            if not chunk:
                                break
                            pos += len(chunk)
                            while not stop.is_set():
                                try:
                                    q.put(chunk, timeout=0.2)
                                    break
                                except _queue.Full:
                                    continue
                    finally:
                        try:
                            r.close()
                        except Exception:
                            pass
                    if pos <= start:
                        break
            except Exception:
                pass
            finally:
                while not stop.is_set():
                    try:
                        q.put(_STOP, timeout=0.2)
                        break
                    except _queue.Full:
                        continue

        th = threading.Thread(target=_produce, name="videoproxy-stream",
                              daemon=True)
        th.start()
        try:
            while True:
                item = q.get()
                if item is _STOP:
                    break
                self.wfile.write(item)
        finally:
            stop.set()

    def _proxy(self, head_only=False):
        target = self._target()
        if not target:
            self.send_error(400, "missing u")
            return
        rng = (self.headers.get("Range") or "").strip()
        m = re.match(r"bytes=(\d+)-(\d*)$", rng)
        start = int(m.group(1)) if m else 0
        end_s = m.group(2) if m else ""
        host = urllib.parse.urlsplit(target).netloc.lower()
        chunked = ("googlevideo" in host or "youtube" in host)
        try:
            if end_s:

                r = self._up(target, start, int(end_s))
                try:
                    self._relay_one(r, head_only)
                finally:
                    r.close()
                return
            if not chunked:

                headers = {"User-Agent": _ua_for(target), "Accept": "*/*",
                           "Accept-Encoding": "identity"}
                if rng:
                    headers["Range"] = rng
                ref = _ref_for(target)
                if ref:
                    headers["Referer"] = ref
                    headers["Origin"] = ref.rstrip("/")
                op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
                r = op.open(urllib.request.Request(target, headers=headers),
                            timeout=20)
                try:
                    self._relay_one(r, head_only)
                finally:
                    r.close()
                return

            probe = self._up(target, start, start + 1023)
            crange = probe.headers.get("Content-Range") or ""
            probe.close()
            total = 0
            if "/" in crange:
                try:
                    total = int(crange.rsplit("/", 1)[1])
                except Exception:
                    total = 0
            if total <= 0:
                r = self._up(target, start, start + 1023)
                try:
                    self._relay_one(r, head_only)
                finally:
                    r.close()
                return
            self._stream_chunked(target, start, total, head_only,
                                 ranged=bool(rng))
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as e:
            try:
                self.send_error(502, "upstream: %s" % e)
            except Exception:
                pass

    def do_GET(self):
        self._proxy(False)

    def do_HEAD(self):
        self._proxy(True)


class _Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


class StreamProxy(object):

    _inst = None
    _lock = threading.Lock()

    def __init__(self):
        self.port = 0
        self._srv = None
        self._thread = None

    @classmethod
    def get(cls):
        with cls._lock:
            if cls._inst is None or cls._inst.port == 0:
                inst = StreamProxy()
                inst.start()
                cls._inst = inst
            return cls._inst

    def start(self):
        try:
            self._srv = _Server(("127.0.0.1", 0), _Handler)
        except Exception:
            self.port = 0
            return
        self.port = self._srv.server_address[1]
        self._thread = threading.Thread(target=self._srv.serve_forever,
                                        daemon=True)
        self._thread.start()

    def stop(self):
        try:
            if self._srv is not None:
                self._srv.shutdown()
                self._srv.server_close()
        except Exception:
            pass
        self.port = 0

    def local_url(self, target):
        if not self.port:
            return target
        return "http://127.0.0.1:%d/v?u=%s" % (
            self.port, urllib.parse.quote(target, safe=""))


def local_url(target):
    return StreamProxy.get().local_url(target)


def _port_free_probe():
    s = socket.socket()
    try:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]
    finally:
        s.close()
