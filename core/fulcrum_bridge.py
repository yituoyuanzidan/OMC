
from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:13523"


PORT_CANDIDATES = (13523, 13521)
TIMEOUT = 3.0
LOCAL_SERVER = "127.0.0.1:25565"


EP_STATUS = ("/api/status", "/api/state", "/status")
EP_LOGIN = ("/api/account/login", "/api/accounts/login", "/api/login")
EP_ACCOUNTS = ("/api/accounts", "/api/account/list")
EP_SERVERS = ("/api/servers", "/api/network")
EP_PROXY_START = ("/api/proxy/start", "/api/start", "/api/proxy/on")
EP_PROXY_STOP = ("/api/proxy/stop", "/api/stop")


def _req(path: str, payload=None, method=None, timeout=TIMEOUT):
    url = BASE + path
    data = None
    headers = {"Content-Type": "application/json"}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data,
                                 headers=headers,
                                 method=method or ("POST" if data else "GET"))
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(req, timeout=timeout) as r:
        raw = r.read()
    try:
        return json.loads(raw.decode("utf-8", "replace"))
    except Exception:
        return {"raw": raw.decode("utf-8", "replace")[:400]}


def _try(paths, payload=None, method=None):
    last = None
    for p in paths:
        try:
            return p, _req(p, payload, method)
        except urllib.error.HTTPError as e:
            last = "%s HTTP %s" % (p, e.code)
        except Exception as e:
            last = "%s %s" % (p, e)
    return "", {"error": last or "全部候选接口都不通"}


_RUN_CACHE = {"t": 0.0, "v": False}


def running(timeout: float = 1.5, force: bool = False) -> bool:
    now = time.time()
    ttl = 1.0 if _RUN_CACHE["v"] else 5.0
    if not force and (now - _RUN_CACHE["t"]) < ttl:
        return _RUN_CACHE["v"]
    v = _running_uncached(timeout)
    _RUN_CACHE["t"], _RUN_CACHE["v"] = now, v
    return v


def _alive_port(timeout: float = 0.35) -> int:
    import socket
    for port in PORT_CANDIDATES:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=timeout):
                return port
        except Exception:
            continue
    return 0


def _port_alive(port: int = 13523, timeout: float = 0.35) -> bool:
    import socket
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=timeout):
            return True
    except Exception:
        return False


def _running_uncached(timeout: float = 1.5) -> bool:
    global BASE
    port = _alive_port()
    if not port:
        return False
    BASE = "http://127.0.0.1:%d" % port
    try:
        _req("/", timeout=0.8)
        return True
    except Exception:
        pass
    for p in EP_STATUS:
        try:
            _req(p, timeout=0.8)
            return True
        except Exception:
            continue
    return False


def exe_path() -> str:
    env = os.environ.get("OMC_FULCRUM")
    if env and os.path.isfile(env):
        return env
    try:
        from .config import Config
        cfg = str(Config().get("fulcrum_path") or "").strip()
        if cfg and os.path.isfile(cfg):
            if cfg.lower().endswith(".bat"):
                sib = os.path.join(os.path.dirname(cfg), "fulcrum",
                                   "Fulcrum.Desktop.exe")
                if os.path.isfile(sib):
                    return sib
            return cfg
    except Exception:
        pass
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for base in (os.path.join(root, "_tools", "fulcrum"),
                 os.path.join(root, "_tools", "Fulcrum.win.x64"),
                 os.path.join(root, "_tools", "fulcrum", "Fulcrum.win.x64")):
        for rel in ("Fulcrum.Desktop.exe",
                    os.path.join("fulcrum", "Fulcrum.Desktop.exe")):
            bp = os.path.join(base, rel)
            if os.path.isfile(bp):
                return bp
    cands = [
        os.path.expandvars(r"%USERPROFILE%\Desktop\Fulcrum.win.x64\fulcrum\Fulcrum.Desktop.exe"),
        os.path.expandvars(r"%USERPROFILE%\Desktop\Fulcrum.win.x64\Fulcrum.Desktop.exe"),
        os.path.expandvars(r"%USERPROFILE%\Desktop\fulcrum.bat"),
    ]
    for p in cands:
        if os.path.isfile(p):
            return p


    roots = [os.path.expandvars(r"%USERPROFILE%\Desktop"),
             os.path.expandvars(r"%USERPROFILE%\Downloads")]
    want = ("fulcrum.desktop.exe",)
    for root in roots:
        if not os.path.isdir(root):
            continue
        try:
            for dirpath, dirnames, filenames in os.walk(root):

                if dirpath[len(root):].count(os.sep) > 4:
                    dirnames[:] = []
                    continue
                for fn in filenames:
                    if fn.lower() in want:
                        found = os.path.join(dirpath, fn)
                        try:
                            from .config import Config
                            cfg = Config()
                            cfg.set("fulcrum_path", found)
                            cfg.save()
                        except Exception:
                            pass
                        return found
        except Exception:
            continue
    return ""


def _hide_windows_by_exe(exe):
    if os.name != "nt":
        return
    try:
        import ctypes
        from ctypes import wintypes
        target = os.path.basename(exe).lower()
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        CB = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        def cb(hwnd, lparam):
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            h = kernel32.OpenProcess(0x1000, False, pid.value)
            if h:
                buf = ctypes.create_unicode_buffer(1024)
                size = wintypes.DWORD(1024)
                if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
                    if os.path.basename(buf.value).lower() == target:
                        user32.ShowWindow(hwnd, 0)
                kernel32.CloseHandle(h)
            return True

        user32.EnumWindows(CB(cb), 0)
    except Exception:
        pass


def ensure_fulcrum_installed():
    if exe_path():
        return exe_path()
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    dest = os.path.join(root, "_tools", "fulcrum")
    try:
        zip_path = os.path.join(root, "_tools", "fulcrum.zip")
        if os.path.isfile(zip_path):
            import zipfile
            os.makedirs(dest, exist_ok=True)
            with zipfile.ZipFile(zip_path) as z:
                z.extractall(dest)
            if exe_path():
                return exe_path()

        import glob
        home = os.path.expanduser("~")
        pats = [
            os.path.join(home, "Desktop", "Fulcrum.win.x64"),
            os.path.join(home, "Desktop", "*", "Fulcrum.win.x64"),
            os.path.join(home, "Downloads", "Fulcrum.win.x64"),
            os.path.join(home, "Downloads", "*", "Fulcrum.win.x64"),
        ]
        for pat in pats:
            for src in glob.glob(pat):
                if os.path.isfile(os.path.join(src, "fulcrum", "Fulcrum.Desktop.exe")):
                    if os.path.isdir(dest):
                        shutil.rmtree(dest, ignore_errors=True)
                    shutil.copytree(src, dest)
                    if exe_path():
                        return exe_path()
    except Exception:
        pass
    return ""

def start_fulcrum(wait: float = 20.0) -> dict:
    if running():
        return {"ok": True, "note": "已经在运行"}
    exe = exe_path() or ensure_fulcrum_installed()
    if not exe:
        return {"ok": False, "note": "找不到 Fulcrum，且 OMC 的 _tools 里没有安装包"}
    try:

        cwd = os.path.dirname(exe)
        si = None
        flags = 0
        if os.name == "nt":
            si = subprocess.STARTUPINFO()
            si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            si.wShowWindow = 0
            flags = 0x08000000
        if exe.lower().endswith(".bat"):
            subprocess.Popen(["cmd", "/c", exe], cwd=cwd, close_fds=True,
                             startupinfo=si, creationflags=flags)
        else:
            subprocess.Popen([exe], cwd=cwd, close_fds=True,
                             startupinfo=si, creationflags=flags)
        _hide_windows_by_exe(exe)
    except Exception as e:
        return {"ok": False, "note": "启动失败：%s" % e}
    deadline = time.time() + wait
    while time.time() < deadline:
        _hide_windows_by_exe(exe)
        if running(force=True):
            _hide_windows_by_exe(exe)
            return {"ok": True, "note": "已启动"}
        time.sleep(0.25)
    return {"ok": False, "note": "等了 %d 秒还没起来（首次要更新资源，可能需要更久）" % wait}


def login(kind: str, account: str, secret: str = "") -> dict:
    if not running():
        return {"ok": False, "note": "Fulcrum 没在运行"}
    payload = {"type": kind, "account": account}
    if kind == "email":
        payload["password"] = secret
        payload["authCode"] = secret
    else:
        payload["phone"] = account
        if secret:
            payload["code"] = secret
    path, res = _try(EP_LOGIN, payload)
    if not path:
        return {"ok": False, "note": res.get("error", "登录接口没找到")}
    if isinstance(res, dict) and (res.get("ok") or res.get("success") or res.get("uid")):
        return {"ok": True, "uid": str(res.get("uid") or res.get("user") or ""),
                "note": "登录成功"}
    return {"ok": False, "note": str(res)[:200]}


def start_proxy(server: str = "布吉岛", role: str = "",
                account_id: str = "", role_tries: int = 8, account_name: str = "") -> dict:
    if not running():
        return {"ok": False, "note": "Fulcrum 没在运行"}
    payload = {"server": server}
    if role:
        payload["role"] = role
    path, res = _try(EP_PROXY_START, payload)
    if not path:
        return {"ok": False, "note": res.get("error", "启动代理的接口没找到")}
    ok = bool(isinstance(res, dict) and (res.get("ok") or res.get("success")
                                         or res.get("running")))

    for _ in range(20):
        if port_open():
            return {"ok": True, "note": "代理已启动"}
        time.sleep(0.15)
    return {"ok": ok, "note": "代理已启动（端口还没就绪）" if ok else str(res)[:200]}


def stop_proxy() -> dict:
    path, res = _try(EP_PROXY_STOP, {})
    return {"ok": bool(path), "note": str(res)[:200]}


def port_open(host: str = "127.0.0.1", port: int = 25565,
              timeout: float = 0.6) -> bool:
    import socket
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except Exception:
        return False


def status() -> dict:
    return {
        "running": running(),
        "port_25565": port_open(),
        "exe": exe_path(),
        "local_server": LOCAL_SERVER,
    }


def ensure_ready(kind="email", account="", secret="", role="") -> dict:
    log = []

    if running():
        log.append("已在运行")
    else:
        r = start_fulcrum()
        log.append(r["note"])
        if not r["ok"]:
            return {"ok": False, "log": log}
    if not r["ok"]:
        return {"ok": False, "log": log}
    if account:
        r = login(kind, account, secret)
        log.append(r["note"])
        if not r["ok"]:
            return {"ok": False, "log": log}
    r = start_proxy(role=role)
    log.append(r["note"])
    return {"ok": r["ok"] and port_open(), "log": log,
            "server": LOCAL_SERVER, "kind": kind, "account": account,
            "secret": secret, "role_name": r.get("role_name") or "",
            "character_id": r.get("character_id") or ""}



EP_RANDOM = ("/api/account/random", "/api/accounts/random", "/api/random-login")


def random_login() -> dict:
    if not running():
        return {"ok": False, "note": "Fulcrum 没在运行"}
    path, res = _try(EP_RANDOM, {})
    if not path:
        return {"ok": False, "note": res.get("error", "随机登录接口没找到（换版本后路径可能变了）")}
    ok = bool(isinstance(res, dict) and (res.get("ok") or res.get("success")
                                         or res.get("uid") or res.get("account")))
    if ok:
        return {"ok": True, "account": str(res.get("account") or res.get("uid") or ""),
                "note": "随机账号已登录"}
    need = "captcha" in json.dumps(res, ensure_ascii=False).lower()
    return {"ok": False,
            "note": "需要在 Fulcrum 控制台手动拖滑块验证码" if need else str(res)[:200]}



def account_store() -> str:
    exe = exe_path()
    if not exe:
        return ""
    return os.path.join(os.path.dirname(exe), "resources", "account.json")


def inject_account(email: str, password: str, name: str = "") -> dict:
    import json, uuid, shutil
    path = account_store()
    if not path or not os.path.isfile(path):
        return {"ok": False, "note": "找不到 Fulcrum 的 account.json"}
    if not email or "@" not in email:
        return {"ok": False, "note": "邮箱格式不对"}
    try:
        raw = open(path, encoding="utf-8-sig").read()
        data = json.loads(raw) if raw.strip() else {}
    except Exception as e:
        return {"ok": False, "note": "account.json 读不出来：%s" % e}
    if not isinstance(data, dict):
        data = {}
    accounts = data.get("accounts")
    if not isinstance(accounts, list):
        accounts = []
    data["accounts"] = accounts
    data.setdefault("sAuths", [])

    for a in accounts:
        if str(a.get("account") or "").lower() == email.lower():
            a["password"] = password
            _write_store(path, data)
            return {"ok": True, "note": "账号已存在，已更新密码", "existed": True}

    accounts.append({
        "account": email,
        "password": password,
        "sAuth": None,
        "name": name or email.split("@")[0],
        "type": "email163",
        "hideUserId": False,
        "hideAccount": False,
        "id": str(uuid.uuid4()),
        "userId": None,
        "token": None,
    })
    _write_store(path, data)
    return {"ok": True, "note": "已写入 Fulcrum 账号列表", "existed": False}


def _write_store(path, data):
    import json, shutil
    try:
        shutil.copy2(path, path + ".bak")
    except Exception:
        pass
    with open(path, "w", encoding="utf-8-sig") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    print(json.dumps(status(), ensure_ascii=False, indent=2))









def _bl():
    from core import bugland
    return bugland


def login(kind: str, account: str, secret: str = "") -> dict:
    bl = _bl()
    if not bl.alive():
        return {"ok": False, "note": "Fulcrum 没在跑"}
    if kind == "email" and account:
        r = inject_account(account, secret)
        if not r.get("ok"):
            return {"ok": False, "note": r.get("note", "")}
    acc = bl._pick(bl.accounts(), account, ("name", "account", "id"))
    if not acc:
        return {"ok": False, "note": "Fulcrum 账号列表里没有 %r" % account}
    r = bl.mcp("auto_login", {"accountId": acc["id"]}, timeout=180)
    logged = [a.get("id") for a in
              (bl.mcp("list_logged_in_accounts").get("data") or [])]
    if r.get("ok") and acc["id"] in logged:
        return {"ok": True, "uid": acc["id"], "note": "登录成功"}
    e = r.get("error") or {}
    code, msg = str(e.get("code", "")), str(e.get("message", ""))
    if "1351" in code or "安全验证" in msg:
        msg += "（网易风控：需要在 Fulcrum 里人工过一次安全验证）"
    return {"ok": False, "note": ("%s %s" % (code, msg)).strip()}


def start_proxy(server: str = "布吉岛", role: str = "",
                account_id: str = "", role_tries: int = 8, account_name: str = "") -> dict:
    bl = _bl()
    if not bl.alive():
        return {"ok": False, "note": "Fulcrum 没在跑"}
    if proxy_active():
        return {"ok": True, "role_name": role or "",
                "note": "代理已在运行 %s（不重复启动，避免掉线）" % LOCAL_SERVER}
    logged = bl.mcp("list_logged_in_accounts").get("data") or []
    if not logged:
        return {"ok": False, "note": "没有已登录账号（先 login）"}
    acc = logged[0]
    if account_name:
        accs_now = _api("/gameaccounts").get("data") or []
        want_ids = {str(x.get("id")) for x in accs_now
                    if str(x.get("account") or "").lower() == str(account_name).lower()}
        for a in logged:
            if str(a.get("id")) in want_ids:
                acc = a
                break
    elif account_id:
        for a in logged:
            if str(a.get("id")) == str(account_id):
                acc = a
                break
    s = []
    for _try in range(4):
        s = bl.mcp("search_servers", {"keyword": server},
                   timeout=60).get("data") or []
        if s:
            break
        time.sleep(0.8)
    if not s:
        return {"ok": False,
                "note": "搜不到网络服 %r（未登录或关键词不对）" % server}
    sv = bl._pick(s, server)
    sid = sv.get("serverId") or sv.get("id")

    chars = []
    for _try in range(max(1, int(role_tries))):
        roles = bl.mcp("list_roles", {"serverId": sid}, timeout=90).get("data") or []

        for item in roles:
            if isinstance(item, dict):
                chars.extend(item.get("characters") or [])
        if not chars:
            chars = [x for x in roles if isinstance(x, dict)
                     and (x.get("entity_id") or x.get("characterId") or x.get("name"))]
        if chars:
            break
        time.sleep(1.0)
    if not chars:
        return {"ok": False,
                "note": "角色接口连续超时：该服下暂时读不到角色，过几秒再点一次一键进服"}
    ro = bl._pick(chars, role, ("name", "characterName", "nickname"))
    cid = (ro.get("characterId") or ro.get("entity_id") or ro.get("id"))

    rr = bl._json("/netservers/proxy/%s" % sid, {"characterId": cid}, timeout=180)
    if rr.get("code") == 1:
        deadline = time.time() + 20
        while time.time() < deadline and not (port_open() or proxy_active()):
            time.sleep(0.15)
        if port_open() or proxy_active():
            return {"ok": True,
                    "role_name": ro.get("name") or "",
                    "character_id": str(cid or ""),
                    "note": "代理已启动 %s（角色 %s）" % (LOCAL_SERVER, ro.get("name"))}

    r = bl.mcp("start_proxy", {"accountId": acc["id"], "serverId": sid,
                               "characterId": cid}, timeout=300)
    ok = bool(r.get("ok")) or port_open()
    return {"ok": ok,
            "role_name": ro.get("name") or "",
            "character_id": str(cid or ""),
            "note": ("代理已启动 %s（角色 %s）" % (LOCAL_SERVER, ro.get("name"))
                     if ok else str(r.get("error") or rr)[:200])}


def ensure_ready(kind="email", account="", secret="", role="") -> dict:
    log = []
    if running():
        log.append("Fulcrum 已在运行")
    else:
        r = start_fulcrum()
        log.append(r["note"])
        if not r["ok"]:
            return {"ok": False, "log": log}
    if account:
        r = login(kind, account, secret)
        log.append(r["note"])
        if not r["ok"]:
            return {"ok": False, "log": log}
    r = start_proxy(role=role)
    log.append(r["note"])
    return {"ok": r["ok"] and port_open(), "log": log, "server": LOCAL_SERVER,
            "kind": kind, "account": account, "secret": secret,
            "role_name": r.get("role_name") or "",
            "character_id": r.get("character_id") or ""}


def join(account="Tester", server="布吉岛", role="", dry_run=False, verbose=True):
    return _bl().join(account, server, role, dry_run, verbose)


def running(timeout: float = 2.0, force: bool = False) -> bool:
    try:
        return _bl().alive(timeout=timeout)
    except Exception:
        return False





def _api(path, payload=None, method=None, timeout=40):
    return _bl()._json(path, payload, method, timeout)


def _typ_of(kind):
    return {"email": "email163", "phone": "phone163", "4399": "com4399"}.get(
        str(kind or "").strip().lower(), kind)


def ensure_account(kind, account, secret="", name="", assume_new=False):
    typ = _typ_of(kind)
    account = (account or "").strip()
    if not account:
        return None

    r = _api("/gameaccounts", None, timeout=20)
    lst = r.get("data") or []
    for a in lst:
        if (str(a.get("account") or "").lower() == account.lower()
                and a.get("type") == typ):

            if typ in ("email163", "com4399") and secret and a.get("password") != secret:
                pay = {"id": a.get("id"), "name": a.get("name") or account,
                       "mode": "accounts", "type": typ, "account": account,
                       "password": secret, "sAuth": None}
                u = _api("/gameaccounts", pay, method="PUT", timeout=30)
                if u.get("code") == 1:
                    a["password"] = secret
            return a
    pay = {"name": name or account[:24], "mode": "accounts", "type": typ,
           "account": account,
           "password": secret if typ in ("email163", "com4399") else None,
           "sAuth": None}
    _api("/gameaccounts", pay, method="POST", timeout=30)
    r = _api("/gameaccounts", None, timeout=20)
    for a in (r.get("data") or []):
        if (str(a.get("account") or "").lower() == account.lower()
                and a.get("type") == typ):
            return a
    return None


def send_sms(kind, account, secret=""):
    acc = ensure_account(kind, account, secret)
    if not acc:
        return {"ok": False, "note": "在 Fulcrum 里添加账号失败"}
    r = _api("/gameaccounts/sms/%s" % acc["id"], {}, timeout=45)
    ok = (r.get("code") == 1)
    return {"ok": ok, "note": r.get("message") or str(r)[:200],
            "account_id": acc.get("id")}


def logged_ids():
    r = _bl().mcp("list_logged_in_accounts", timeout=20)
    return [a.get("id") for a in (r.get("data") or [])] if r.get("ok") else []


def login(kind, account, secret="", sms_code="", name="", accobj=None,
          check_logged=True):
    bl = _bl()
    if not bl.alive():
        return {"ok": False, "note": "Fulcrum 没在跑"}
    typ = _typ_of(kind)
    acc = accobj or ensure_account(kind, account, secret, name=name)
    if not acc:
        return {"ok": False, "note": "Fulcrum 账号列表里没有 %r（新增失败）" % account}
    aid = acc["id"]
    if check_logged and aid in logged_ids():
        return {"ok": True, "uid": aid, "note": "%s 已登录" % acc.get("name")}
    if typ == "phone163" and not sms_code:
        return {"ok": False, "need_sms": True, "account_id": aid,
                "note": "需要短信验证码（点一次一键进服会发验证码）"}
    if typ == "com4399":

        r = {}
        for _ in range(4):
            sid, cap = bl.captcha_4399()
            r = _api("/gameaccounts/login",
                     {"id": aid, "session_id": sid, "captcha": cap}, timeout=90)
            if r.get("code") == 1:
                return {"ok": True, "uid": aid, "note": r.get("message") or "登录成功"}
            m = str(r.get("message") or "")
            if "验证码" not in m:
                break
            time.sleep(0.6)
    else:
        pay = {"id": aid, "session_id": None, "captcha": None}
        if typ == "phone163":
            pay["sms_code"] = str(sms_code).strip()
        r = _api("/gameaccounts/login", pay, timeout=90)
        if r.get("code") == 1:
            return {"ok": True, "uid": aid, "note": r.get("message") or "登录成功"}
    msg = str(r.get("message") or r.get("msg") or r)[:240]
    code = str(r.get("code"))
    if "1351" in code or "安全验证" in msg or "风控" in msg:
        msg += "（网易风控：需人工在该账号的安全中心/客户端过一次安全验证）"
    return {"ok": False, "note": (code + " " + msg).strip()}


def ensure_ready(kind="email", account="", secret="", role="", sms_code=""):
    log = []
    if running():
        log.append("Fulcrum 已在运行")
    else:
        r = start_fulcrum()
        log.append(r.get("note", ""))
        if not r.get("ok"):
            return {"ok": False, "log": log}
    if account:

        try:
            ids_now = logged_ids()
            accs = _api("/gameaccounts").get("data") or []
            target_id = ""
            for a in accs:
                if str(a.get("account") or "").lower() == str(account).lower():
                    target_id = str(a.get("id") or "")
                    break
            logged_first = str(ids_now[0]) if ids_now else ""

            if (proxy_active() and target_id and logged_first != target_id) or \
                    (not target_id) or \
                    (target_id and target_id not in {str(i) for i in ids_now} and ids_now):
                _restart_fulcrum_for_random(log)
        except Exception:
            pass
        r = login(kind, account, secret, sms_code=sms_code)
        log.append(r.get("note", ""))
        if not r.get("ok"):
            return {"ok": False, "log": log, "need_sms": bool(r.get("need_sms"))}
    r = start_proxy(role=role)
    log.append(r.get("note", ""))
    return {"ok": bool(r.get("ok")) and (port_open() or proxy_active()),
            "log": log, "server": LOCAL_SERVER,
            "kind": kind, "account": account, "secret": secret,
            "role_name": r.get("role_name") or "",
            "character_id": r.get("character_id") or ""}



def _data_dir():
    try:
        from .platform_utils import data_dir
        return data_dir()
    except Exception:
        return os.path.join(os.path.expanduser("~"), ".simple_mc_launcher")


def pool_4399_path():
    return os.path.join(_data_dir(), "bugland_4399.txt")


def load_4399_pool():
    p = pool_4399_path()
    if not os.path.isfile(p):

        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        bundled = os.path.join(root, "_tools", "bugland_4399.txt")
        if os.path.isfile(bundled):
            p = bundled
    rows = []
    if not os.path.isfile(p):
        return rows
    try:
        for line in open(p, encoding="utf-8", errors="ignore"):
            s = line.strip()
            if not s:
                continue
            if "----" in s:
                a, _, b = s.partition("----")
            elif "账号:" in s and "密码:" in s:
                a = s.split("账号:", 1)[1].split("密码:", 1)[0].strip()
                b = s.split("密码:", 1)[1].strip()
            else:
                continue
            if a and b:
                rows.append((a.strip(), b.strip()))
    except Exception:
        pass
    return rows


def _delete_account(aid):
    try:
        _api("/gameaccounts/%s" % aid, method="DELETE", timeout=20)
    except Exception:
        pass


def _delete_many_async(ids):
    ids = [x for x in (ids or []) if x]
    if not ids:
        return

    def work():
        for aid in ids:
            _delete_account(aid)

    try:
        import threading
        threading.Thread(target=work, daemon=True).start()
    except Exception:
        work()


def ok_4399_path():
    return os.path.join(_data_dir(), "bugland_4399_ok.txt")


def load_ok_4399():
    p = ok_4399_path()
    rows = []
    if not os.path.isfile(p):
        return rows
    try:
        for line in open(p, encoding="utf-8", errors="ignore"):
            s = line.strip()
            if "----" in s:
                a, _, b = s.partition("----")
                if a.strip() and b.strip():
                    rows.append((a.strip(), b.strip()))
    except Exception:
        pass
    return rows


def save_ok_4399(account, password):
    account = (account or "").strip()
    password = (password or "").strip()
    if not account or not password:
        return
    rows = [(account, password)]
    rows += [r for r in load_ok_4399() if r[0] != account]
    try:
        p = ok_4399_path()
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            for a, b in rows[:20]:
                f.write("%s----%s\n" % (a, b))
    except Exception:
        pass


def _restart_fulcrum_for_random(log):
    try:
        subprocess.run(["taskkill", "/F", "/IM", "Fulcrum.Desktop.exe"],
                       capture_output=True, text=True, timeout=15)
    except Exception:
        pass
    time.sleep(1.2)
    r = start_fulcrum()
    log.append(r.get("note", "") or "Fulcrum 已重启")
    return bool(r.get("ok"))


def ensure_ready_random(role="", max_tries=1, seed=None, force_new=True,
                        exclude=None):
    log = []
    if not running():
        r = start_fulcrum()
        log.append(r.get("note", ""))
        if not r.get("ok"):
            return {"ok": False, "log": log}
    t0 = time.time()
    excluded = {str(x).strip() for x in (exclude or []) if str(x).strip()}
    excluded.add("63831673075")

    ids_now = logged_ids()
    accs = _api("/gameaccounts").get("data") or []
    name_by_id = {str(a.get("id")): str(a.get("account") or "") for a in accs}

    for i in ids_now[:1]:
        nm = name_by_id.get(str(i), "")
        if nm:
            excluded.add(nm)
    ok_rows = load_ok_4399()

    if force_new and (ids_now or proxy_active()):
        if not _restart_fulcrum_for_random(log):
            return {"ok": False, "log": log + ["Fulcrum 重启失败，无法换随机号"]}
    rows = load_4399_pool()
    if not rows:
        return {"ok": False, "log": log + [
            "4399 账号池为空：把「账号----密码」每行一条写到 %s" % pool_4399_path()]}
    rows = [x for x in rows if x[0] not in excluded]


    known = [x for x in ok_rows if x[0] not in excluded]
    import random as _r
    rnd = _r.Random(seed) if seed is not None else _r
    rnd.shuffle(known)
    rnd.shuffle(rows)
    if known:
        picked = known[:1]
        log.append("从已验证账号里随机选 1 个（排除当前/已绑定/上次）…")
    else:
        picked = rows[:1]
        log.append("随机试 1 个未绑定账号（不使用缓存）…")
    log.append("随机试 %d 个未绑定账号（不使用缓存）…" % len(picked))
    failed = []
    for i, (acc, pw) in enumerate(picked, 1):
        accobj = ensure_account("4399", acc, pw)
        if not accobj:
            continue
        aid = accobj.get("id")
        r = login("4399", acc, pw, accobj=accobj, check_logged=False)
        if not r.get("ok"):
            failed.append(aid)
            log.append("随机号 %s 登录失败：%s" % (acc, r.get("note")))
            continue
        sp = start_proxy(role=role, account_id=aid, role_tries=2,
                         account_name=acc)
        if sp.get("ok") and (port_open() or proxy_active()):
            log.append("随机成功：%s（%.1fs）" % (acc, time.time() - t0))
            save_ok_4399(acc, pw)
            _delete_many_async(failed)
            return {"ok": True, "log": log + [sp.get("note", "")],
                    "server": LOCAL_SERVER, "elapsed": round(time.time() - t0, 1),
                    "kind": "4399", "account": acc, "secret": pw,
                    "role_name": sp.get("role_name") or "",
                    "character_id": sp.get("character_id") or ""}
        failed.append(aid)
        log.append("随机号 %s 没有布吉岛角色" % acc)
    _delete_many_async(failed)
    return {"ok": False, "log": log + [
        "随机账号未成功；已停止继续试号，避免封号。建议使用已保存角色或绑定自己的账号"],
        "elapsed": round(time.time() - t0, 1)}


def proxy_active():
    if port_open():
        return True
    try:
        out = subprocess.run(["netstat", "-ano"], capture_output=True,
                             text=True, timeout=5)
        for line in (out.stdout or "").splitlines():
            if ":25565" in line and "ESTABLISHED" in line.upper():
                return True
    except Exception:
        pass
    return False
