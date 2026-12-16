
import html
import json
import os
import socket
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

_STATE = {}
_LOCK = threading.Lock()
TTL = 180



_QR_PNG_CACHE = {}
_QR_CACHE_MAX = 24


def _purge():
    now = time.time()
    for k, v in list(_STATE.items()):
        if now - v["created"] > TTL and v["status"] == "pending":
            v["status"] = "expired"


def _adapter_ips():
    import ctypes
    import ctypes.wintypes as wt
    import socket as _s

    class _Head(ctypes.Union):
        class _Inner(ctypes.Structure):
            _fields_ = [("Length", wt.ULONG), ("IfIndex", wt.DWORD)]
        _fields_ = [("Alignment", ctypes.c_ulonglong), ("_s", _Inner)]

    class _SocketAddress(ctypes.Structure):
        _fields_ = [("lpSockaddr", ctypes.c_void_p),
                    ("iSockaddrLength", ctypes.c_int)]

    class _Unicast(ctypes.Structure):
        pass

    _Unicast._fields_ = [
        ("Head", _Head),
        ("Next", ctypes.POINTER(_Unicast)),
        ("Address", _SocketAddress),
    ]

    class _Addr(ctypes.Structure):
        pass

    _Addr._fields_ = [
        ("Head", _Head),
        ("Next", ctypes.POINTER(_Addr)),
        ("AdapterName", ctypes.c_char_p),
        ("FirstUnicastAddress", ctypes.POINTER(_Unicast)),
        ("FirstAnycastAddress", ctypes.c_void_p),
        ("FirstMulticastAddress", ctypes.c_void_p),
        ("FirstDnsServerAddress", ctypes.c_void_p),
        ("DnsSuffix", ctypes.c_wchar_p),
        ("Description", ctypes.c_wchar_p),
        ("FriendlyName", ctypes.c_wchar_p),
        ("PhysicalAddress", ctypes.c_ubyte * 8),
        ("PhysicalAddressLength", wt.ULONG),
        ("Flags", wt.ULONG),
        ("Mtu", wt.ULONG),
        ("IfType", wt.ULONG),
        ("OperStatus", ctypes.c_int),
    ]

    AF_UNSPEC = 0
    FLAGS = 0x0002 | 0x0004 | 0x0008
    size = wt.ULONG(15 * 1024)
    buf = ctypes.create_string_buffer(size.value)
    fn = ctypes.windll.iphlpapi.GetAdaptersAddresses
    fn.argtypes = [wt.ULONG, wt.ULONG, ctypes.c_void_p, ctypes.c_void_p,
                   ctypes.POINTER(wt.ULONG)]
    fn.restype = wt.ULONG
    rc = fn(AF_UNSPEC, FLAGS, None, buf, ctypes.byref(size))
    if rc == 111:
        buf = ctypes.create_string_buffer(size.value)
        rc = fn(AF_UNSPEC, FLAGS, None, buf, ctypes.byref(size))
    if rc != 0:
        return []

    out = []
    p = ctypes.cast(buf, ctypes.POINTER(_Addr))
    while p:
        a = p.contents
        for u in _iter_unicast(a.FirstUnicastAddress):
            if not u.lpSockaddr:
                continue
            raw = ctypes.string_at(u.lpSockaddr, u.iSockaddrLength)
            if len(raw) >= 8 and raw[0] == 2:
                out.append((a.FriendlyName or "", a.Description or "",
                            int(a.IfType), socket.inet_ntoa(raw[4:8]),
                            int(a.OperStatus)))
        p = a.Next
    return out


def _iter_unicast(first):
    p = first
    while p:
        a = p.contents
        yield a.Address
        p = a.Next



_VIRTUAL_HINTS = ("vethernet", "hyper-v", "wsl", "docker", "virtualbox",
                  "vmware", "loopback", "tap", "tunnel", "npcap", "zerotier",
                  "tailscale", "radmin", "hamachi", "蓝牙", "bluetooth",
                  "wireguard", "openvpn", "tun0", "tun1", "vpn")

_IP_CACHE = {"ip": "", "at": 0.0}
IP_CACHE_SEC = 30


def _score(iftype, ip, name):
    s = 0
    if ip.startswith("192.168."):
        s += 0
    elif ip.startswith("10."):
        s += 1
    elif ip.startswith("172."):
        s += 3
    else:
        s += 6
    if iftype == 71:
        s -= 1
    elif iftype == 6:
        s -= 0
    else:
        s += 2
    return s


def lan_ip(force=False):
    now = time.time()
    if not force and _IP_CACHE["ip"] and now - _IP_CACHE["at"] < IP_CACHE_SEC:
        return _IP_CACHE["ip"]

    best = None
    try:
        for friendly, desc, iftype, ip, status in _adapter_ips():
            if status != 1:
                continue
            if ip.startswith(("127.", "169.254.", "0.")):
                continue
            if iftype in (24, 53, 131):
                continue
            name = (friendly + " " + desc).lower()
            if any(h in name for h in _VIRTUAL_HINTS):
                continue
            score = _score(iftype, ip, name)
            if best is None or score < best[0]:
                best = (score, ip)
    except Exception:
        best = None

    ip = best[1] if best else ""
    if not ip:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect(("114.114.114.114", 80))
            ip = s.getsockname()[0]
        except Exception:
            ip = "127.0.0.1"
        finally:
            try:
                s.close()
            except Exception:
                pass

    _IP_CACHE["ip"] = ip
    _IP_CACHE["at"] = now
    return ip


def new_ticket(kind="wechat", name="", port=8901, action="login"):
    _purge()
    ticket = uuid.uuid4().hex[:10].upper()
    with _LOCK:
        _STATE[ticket] = {"status": "pending", "created": time.time(),
                          "kind": kind, "name": name, "port": port,
                          "action": action or "login",
                          "confirmed_by": ""}
    return ticket


def state(ticket):
    with _LOCK:
        v = _STATE.get(ticket)
        if not v:
            return "missing"
        return v["status"]


def confirm(ticket, who=""):
    with _LOCK:
        v = _STATE.get(ticket)
        if not v:
            return False
        if v["status"] != "pending":
            return False
        v["status"] = "confirmed"
        v["confirmed_by"] = who
        return True


def cancel(ticket):
    with _LOCK:
        v = _STATE.get(ticket)
        if v:
            v["status"] = "cancelled"


def drop(ticket):
    with _LOCK:
        _STATE.pop(ticket, None)


def url_for(ticket, port):
    host = lan_ip()
    if int(port) == 80:
        return "http://%s/q/%s" % (host, ticket)
    return "http://%s:%d/q/%s" % (host, port, ticket)


def qr_png(ticket, port, scale=6):
    key = (ticket, port, scale)
    hit = _QR_PNG_CACHE.get(key)
    if hit:
        return hit
    try:
        import qrcode
    except Exception:
        return b""
    try:


        q = qrcode.QRCode(version=None, error_correction=qrcode.constants.ERROR_CORRECT_M,
                          box_size=max(2, int(scale)), border=2)
        q.add_data(url_for(ticket, port))
        q.make(fit=True)
        img = q.make_image(fill_color="black", back_color="white")
        from io import BytesIO
        buf = BytesIO()
        img.save(buf, "PNG")
        data = buf.getvalue()
        if len(_QR_PNG_CACHE) >= _QR_CACHE_MAX:
            _QR_PNG_CACHE.clear()
        _QR_PNG_CACHE[key] = data
        return data
    except Exception:
        return b""


def qr_png_bytes(ticket, port, scale=6):
    png = qr_png(ticket, port, scale)
    if png:
        return png, ""
    try:
        import qrcode
    except Exception as e:
        return b"", "缺少 qrcode 库（%s）" % e
    return b"", "二维码渲染失败"



_PAGE = """<!doctype html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<link rel="icon" href="data:,">
<title>OMC 登录确认</title>
<style>
body{margin:0;background:#12151B;color:#E8EDF5;
font-family:-apple-system,"PingFang SC","Microsoft YaHei",sans-serif;
display:flex;align-items:center;justify-content:center;min-height:100vh}
.box{width:min(92vw,420px);background:#1C2029;border-radius:16px;padding:24px}
.h{font-size:20px;font-weight:700;margin:0 0 8px}
.s{color:#9AA3B2;font-size:13px;line-height:1.6;margin:0 0 18px}
.k{color:#9AA3B2;font-size:12px;margin:0 0 4px}
.v{font-size:15px;margin:0 0 14px;word-break:break-all}
.btn{display:block;width:100%;border:0;border-radius:10px;padding:14px;
font-size:16px;font-weight:600;margin-top:10px;color:#fff;background:#3FB950}
.btn2{background:#2A3040;color:#C7CEFB}
.tip{color:#6F7787;font-size:12px;margin-top:14px;line-height:1.5}
</style></head><body><div class="box">
<p class="h">__TITLE__</p>
<p class="s">__DESC__</p>
<p class="k">渠道</p><div class="v">__KIND__</div>
<p class="k">__LABEL__</p><div class="v">__NAME__</div>
<p class="k">请求时间</p><div class="v">__WHEN__</div>
<form method="post" action="/q/__TICKET__/ok">
<button class="btn" type="submit">__BTN__</button></form>
<form method="post" action="/q/__TICKET__/no">
<button class="btn btn2" type="submit">不是我，取消</button></form>
<p class="tip">确认后可以关掉这个页面。如果不是你本人在登录，直接点取消。<br>
页面打不开或转圈很久：点右上角「…」选「在浏览器打开」，或者直接把上面的网址复制到手机自带浏览器；
电脑和手机要在同一个 Wi-Fi，手机别用流量。</p>
</div></body></html>"""

_DONE = """<!doctype html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>OMC</title><style>body{margin:0;background:#12151B;color:#E8EDF5;
font-family:-apple-system,"PingFang SC","Microsoft YaHei",sans-serif;
display:flex;align-items:center;justify-content:center;min-height:100vh}
.d{background:#1C2029;border-radius:16px;padding:28px;font-size:16px;
text-align:center;line-height:1.7}</style></head>
<body><div class="d">__MSG__</div></body></html>"""


class _Handler(BaseHTTPRequestHandler):
    server_version = "OMC-QR"


    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def _send(self, code, body, ctype="text/html; charset=utf-8"):
        data = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))

        self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
        self.send_header("Pragma", "no-cache")
        self.send_header("Connection", "keep-alive")
        self.end_headers()
        try:
            self.wfile.write(data)
        except OSError:
            pass

    def _send_204(self):
        self.send_response(204)
        self.send_header("Content-Length", "0")
        self.send_header("Cache-Control", "max-age=86400")
        self.send_header("Connection", "keep-alive")
        self.end_headers()

    def do_GET(self):
        path = self.path.split("?")[0]


        if path in ("/favicon.ico", "/apple-touch-icon.png"):
            self._send_204()
            return
        if path.startswith("/q/"):
            ticket = path[3:].strip("/")
            with _LOCK:
                v = _STATE.get(ticket)
            if not v:
                self._send(404, _DONE.replace("__MSG__", "这个二维码已经失效了。"))
                return
            if v["status"] != "pending":
                msg = ("已经在电脑上登录了。" if v["status"] == "confirmed"
                       else "这次登录已取消，请重新生成二维码。")
                self._send(200, _DONE.replace("__MSG__", msg))
                return
            when = time.strftime("%H:%M:%S", time.localtime(v["created"]))
            if (v.get("action") or "login") == "register":
                title = "确认在这台电脑上注册 OMC"
                desc = ("点「确认注册」之后，启动器会用下面这个名字新建一个本地账号，"
                        "并立刻登录进去。这个账号没有密码，之后随时可以在电脑上设置。"
                        "别把这个页面转发给别人。")
                label, btn = "要注册的账号", "确认注册"
            else:
                title = "确认在电脑上登录 OMC"
                desc = ("请核对下面的信息，确认是你自己的操作。点「确认登录」之后，"
                        "电脑上的启动器才会登录，别把这个页面转发给别人。")
                label, btn = "登录到账号", "确认登录"
            body = (_PAGE.replace("__TITLE__", title)
                    .replace("__DESC__", desc)
                    .replace("__LABEL__", label)
                    .replace("__BTN__", btn)
                    .replace("__KIND__", html.escape(v.get("kind") or ""))
                    .replace("__NAME__", html.escape(v.get("name") or "（未指定）"))
                    .replace("__WHEN__", when)
                    .replace("__TICKET__", ticket))
            self._send(200, body)
        else:
            self._send(404, _DONE.replace("__MSG__", "没有这个页面。"))

    def do_POST(self):
        path = self.path.split("?")[0]
        if path.startswith("/q/") and (path.endswith("/ok") or path.endswith("/no")):
            parts = path.strip("/").split("/")
            ticket = parts[1] if len(parts) > 1 else ""
            ok = path.endswith("/ok")
            if ok:
                done = confirm(ticket, "手机端")
                act = "register"
                with _LOCK:
                    act = ((_STATE.get(ticket) or {}).get("action") or "login")
                msg = ("已确认，请回到电脑上的启动器完成注册。" if act == "register"
                       else "已确认，请回到电脑上的启动器。")
            else:
                cancel(ticket)
                done = True
                msg = "已取消这次登录。"
            if not done:
                msg = "这个二维码已经失效了。"
            self._send(200, _DONE.replace("__MSG__", msg))
        else:
            self._send(404, _DONE.replace("__MSG__", "没有这个页面。"))


class _QrHttpd(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True
    request_queue_size = 32




PREFERRED_PORTS = (80, 8080, 8901, 8902, 8903, 8904, 8905, 8906, 8907, 8908)


class QrServer(object):

    def __init__(self, port=None):
        self.port = port or 0
        self.httpd = None
        self.thread = None

    def start(self):
        if self.httpd:
            return self.port
        cands = list(PREFERRED_PORTS)
        if self.port and self.port not in cands:
            cands.insert(0, self.port)
        for p in cands:
            try:
                self.httpd = _QrHttpd(("0.0.0.0", p), _Handler)
                self.port = p
                break
            except Exception:
                self.httpd = None
        if not self.httpd:
            return 0
        self.thread = threading.Thread(target=self.httpd.serve_forever,
                                       daemon=True)
        self.thread.start()
        return self.port

    def stop(self):
        if self.httpd:
            try:
                self.httpd.shutdown()
                self.httpd.server_close()
            except Exception:
                pass
            self.httpd = None
