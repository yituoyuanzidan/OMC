
from __future__ import annotations

import argparse
import json
import os
import socket
import sys
import time
import urllib.error
import urllib.request

BASE = "http://localhost:13521"
API = BASE + "/api/v1"
AGENT = BASE + "/agent/v1"
LOCAL_SERVER = "127.0.0.1:25565"
INSTALL = os.path.expandvars(
    r"%USERPROFILE%\Desktop\新建文件夹 (11)\Fulcrum.win.x64\fulcrum")
TOKEN_FILE = os.path.join(INSTALL, "resources", "ai.json")

_opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))



def _http(path, payload=None, method=None, timeout=30.0, headers=None):
    url = path if path.startswith("http") else (API + path)
    data = None
    hdr = {"Content-Type": "application/json"}
    if headers:
        hdr.update(headers)
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=hdr,
                                 method=method or ("POST" if data else "GET"))
    try:
        with _opener.open(req, timeout=timeout) as r:
            return r.status, r.headers.get("Content-Type", ""), r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("Content-Type", ""), e.read()
    except Exception as e:
        return 0, "exception", repr(e).encode("utf-8", "replace")


def _json(path, payload=None, method=None, timeout=30.0):
    st, _ct, body = _http(path, payload, method, timeout)
    txt = body.decode("utf-8-sig", "replace")
    if st == 0:
        return {"code": -1, "message": "连不上 Fulcrum：" + txt, "_status": 0}
    try:
        d = json.loads(txt)
    except Exception:
        return {"code": -2, "message": "非 JSON 响应", "raw": txt[:400], "_status": st}
    if isinstance(d, dict):
        d.setdefault("_status", st)
    return d


def read_token(path=TOKEN_FILE):
    try:
        with open(path, encoding="utf-8-sig") as f:
            return (json.load(f) or {}).get("mcp_token", "") or ""
    except Exception:
        return ""


TOKEN = read_token()


def mcp(name, arguments=None, timeout=180.0):
    st, _ct, body = _http(AGENT + "/tools/" + name, {"arguments": arguments or {}},
                          timeout=timeout,
                          headers={"Authorization": "Bearer " + TOKEN})
    txt = body.decode("utf-8-sig", "replace")
    if st == 0:
        return {"ok": False, "data": None, "error": {"code": "UNREACHABLE", "message": txt}}
    try:
        d = json.loads(txt)
    except Exception:
        return {"ok": False, "data": None,
                "error": {"code": "BAD_JSON", "message": txt[:300]}}
    if not isinstance(d, dict):
        return {"ok": False, "data": None,
                "error": {"code": "BAD_SHAPE", "message": str(d)[:200]}}
    d.setdefault("ok", False)
    d.setdefault("data", None)
    d.setdefault("error", None)
    return d



def alive(timeout=3.0):
    st, _ct, _b = _http("/system/config", timeout=timeout)
    return st == 200


def port_open(host="127.0.0.1", port=25565, timeout=0.6):
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except Exception:
        return False


def accounts():
    return (_json("/gameaccounts").get("data") or [])


def login_raw(account_id, session_id=None, captcha=None, sms_code=None):
    p = {"id": account_id}
    if session_id is not None:
        p["session_id"] = session_id
    if captcha is not None:
        p["captcha"] = captcha
    if sms_code is not None:
        p["sms_code"] = sms_code
    return _json("/gameaccounts/login", p, timeout=60)


def captcha_4399(refresh=True):
    if refresh:
        sid = _json("/captcha/c4399refresh", {}, timeout=30).get("data")
    else:
        sid = _json("/captcha/c4399id").get("data")
    txt = _json("/captcha/c4399content").get("data")
    return sid, txt


def send_sms(account_id):
    return _json("/gameaccounts/sms/%s" % account_id, {}, timeout=40)


def _pick(cands, keyword, keys=("name", "serverName", "roleName", "nickname")):
    if not cands:
        return None
    if keyword:
        for c in cands:
            for k in keys:
                if str(c.get(k, "")) == keyword:
                    return c
        for c in cands:
            for k in keys:
                if keyword in str(c.get(k, "")):
                    return c
        for c in cands:
            for k in ("serverId", "id", "characterId"):
                if str(c.get(k, "")) == keyword:
                    return c
    return cands[0]



class _Join:
    def __init__(self, account, server, role, dry_run, verbose):
        self.account_key = account
        self.server_key = server
        self.role_key = role
        self.dry_run = dry_run
        self.verbose = verbose
        self.stages = []
        self.account = self.server = self.role = None

    def log(self, s):
        if self.verbose:
            print("[bugland] " + s, flush=True)

    def stage(self, name, ok, code="", message="", data=None, **extra):
        st = {"stage": name, "ok": bool(ok), "code": code,
              "message": message, "data": data}
        st.update(extra)
        self.stages.append(st)
        self.log("%-9s %s %s %s" % (name, "OK  " if ok else "FAIL", code, message))
        return st


    def s_fulcrum(self):
        t = time.time()
        if alive():
            return self.stage("fulcrum", True, "ALIVE", "localhost:13521 可访问",
                              elapsed=round(time.time() - t, 2))
        return self.stage("fulcrum", False, "DOWN", "Fulcrum.Desktop.exe 没在跑",
                          elapsed=round(time.time() - t, 2))


    def s_account(self):
        t = time.time()
        r = mcp("list_accounts", timeout=20)
        if not r.get("ok"):
            return self.stage("account", False, "LIST_FAIL", str(r.get("error")),
                              elapsed=round(time.time() - t, 2))
        lst = r.get("data") or []
        self.account = _pick(lst, self.account_key, ("name", "type", "id"))
        if not self.account:
            return self.stage("account", False, "NO_ACCOUNT",
                              "没有匹配的账号：%r" % self.account_key, lst,
                              elapsed=round(time.time() - t, 2))
        return self.stage("account", True, "FOUND",
                          "%s (%s)" % (self.account.get("name"), self.account.get("type")),
                          self.account, elapsed=round(time.time() - t, 2))

    def _logged_in(self):
        r = mcp("list_logged_in_accounts", timeout=20)
        return [a.get("id") for a in (r.get("data") or [])] if r.get("ok") else []


    def s_login(self):
        t = time.time()
        aid = self.account["id"]
        if aid in self._logged_in():
            return self.stage("login", True, "ALREADY",
                              "%s 已登录" % self.account.get("name"),
                              elapsed=round(time.time() - t, 2))

        r = mcp("auto_login", {"accountId": aid}, timeout=180)
        if r.get("ok") and aid in self._logged_in():
            return self.stage("login", True, "AUTO_LOGIN", "登录成功", r.get("data"),
                              elapsed=round(time.time() - t, 2))

        err = r.get("error") or {}
        code, msg = str(err.get("code", "")), str(err.get("message", ""))


        if self.account.get("type") == "com4399" and "1351" not in code:
            sid, cap = captcha_4399()
            if cap:
                r2 = login_raw(aid, sid, cap)
                if r2.get("code") == 1 or aid in self._logged_in():
                    return self.stage("login", True, "CAPTCHA_LOGIN",
                                      "4399 验证码登录成功", r2.get("data"),
                                      elapsed=round(time.time() - t, 2))
                code, msg = str(r2.get("code")), str(r2.get("message"))

        hint = ""
        if "1351" in code or "安全验证" in msg:
            hint = ("网易账号风控：需人工在 Fulcrum 里（或网易账号安全中心）完成一次"
                    "安全验证，通过后再调 join()")
        elif "密码" in msg:
            hint = "密码/授权码不对：更新 Fulcrum 的 resources/account.json 后重试"
        return self.stage("login", False, code, msg, {"mcp_error": err},
                          hint=hint, elapsed=round(time.time() - t, 2))


    def s_server(self):
        t = time.time()
        r = mcp("search_servers", {"keyword": self.server_key}, timeout=60)
        lst = (r.get("data") or []) if r.get("ok") else []
        if not lst:
            p = mcp("list_servers", {"page": 1}, timeout=60)
            lst = (p.get("data") or []) if p.get("ok") else []
        if not lst:
            return self.stage("server", False, "NO_SERVER",
                              "搜不到网络服（未登录时列表恒为空）",
                              {"mcp_error": r.get("error")},
                              elapsed=round(time.time() - t, 2))
        self.server = _pick(lst, self.server_key)
        sid = self.server.get("serverId") or self.server.get("id")
        return self.stage("server", True, "FOUND",
                          "%s (%s)" % (self.server.get("name"), sid),
                          self.server, elapsed=round(time.time() - t, 2))


    def s_role(self):
        t = time.time()
        sid = self.server.get("serverId") or self.server.get("id")
        r = mcp("list_roles", {"serverId": sid}, timeout=90)
        lst = (r.get("data") or []) if r.get("ok") else []
        chars = []
        for item in lst:
            if isinstance(item, dict):
                chars.extend(item.get("characters") or [])
        if not chars:
            chars = [x for x in lst if isinstance(x, dict)
                     and (x.get("entity_id") or x.get("characterId")
                          or x.get("name"))]
        if not chars:
            return self.stage("role", False, "NO_ROLE", "该服没有角色 / 登录态缺失",
                              {"mcp_error": r.get("error")},
                              elapsed=round(time.time() - t, 2))
        self.role = _pick(chars, self.role_key)
        cid = (self.role.get("characterId") or self.role.get("entity_id")
               or self.role.get("id"))
        return self.stage("role", True, "FOUND",
                          "%s (%s)" % (self.role.get("name"), cid), self.role,
                          elapsed=round(time.time() - t, 2))


    def s_proxy(self):
        t = time.time()
        if self.dry_run:
            return self.stage("proxy", True, "DRY_RUN", "dry-run，不启动代理",
                              elapsed=round(time.time() - t, 2))
        args = {"accountId": self.account["id"],
                "serverId": self.server.get("serverId") or self.server.get("id"),
                "characterId": self.role.get("characterId") or self.role.get("id")}
        r = mcp("start_proxy", args, timeout=300)
        if not r.get("ok"):
            e = r.get("error") or {}
            if "CONFIRM" in str(e.get("code", "")).upper() or \
                    "确认" in str(e.get("message", "")):
                self._auto_confirm()
                r = mcp("start_proxy", args, timeout=300)
            if not r.get("ok"):
                e = r.get("error") or {}
                return self.stage("proxy", False, str(e.get("code", "FAIL")),
                                  str(e.get("message", "")), e,
                                  elapsed=round(time.time() - t, 2))
        return self.stage("proxy", True, "STARTED", "代理已启动", r.get("data"),
                          elapsed=round(time.time() - t, 2))

    def _auto_confirm(self):
        d = _json("/ai/confirmations", timeout=15)
        items = d.get("data") or []
        for it in (items if isinstance(items, list) else []):
            cid = it.get("id") or it.get("confirmationId")
            if not cid:
                continue
            for p in ("/ai/confirmations/%s/approve" % cid,
                      "/ai/confirmations/%s/confirm" % cid):
                if _json(p, {}, timeout=20).get("code") == 1:
                    return True
        return False


    def s_verify(self):
        t = time.time()
        r = mcp("list_running_services", timeout=30)
        svcs = (r.get("data") or []) if r.get("ok") else []
        sid = str(self.server.get("serverId") or self.server.get("id"))
        mine = [s for s in svcs if str(s.get("serverId", "")) == sid]
        port = port_open()
        ok = bool(mine) or port or self.dry_run
        return self.stage("verify", ok, "RUNNING" if ok else "NOT_RUNNING",
                          "服务 %d 条，25565 %s" % (len(svcs),
                                                 "已监听" if port else "未监听"),
                          {"services": svcs, "port_25565": port, "matched": mine},
                          elapsed=round(time.time() - t, 2))

    def run(self):
        t0 = time.time()
        self.log("account=%r server=%r role=%r dry_run=%s"
                 % (self.account_key, self.server_key, self.role_key, self.dry_run))
        out = {"ok": False, "stage": "", "error": "", "hint": "", "stages": self.stages,
               "account": None, "server": None, "role": None,
               "local_server": LOCAL_SERVER, "elapsed": 0.0}

        def fail(st):
            out["stage"] = st["stage"]
            out["error"] = (str(st.get("code", "")) + " " + str(st.get("message", ""))).strip()
            out["hint"] = st.get("hint", "") or ""
            out["elapsed"] = round(time.time() - t0, 2)
            return out

        st = self.s_fulcrum()
        if not st["ok"]:
            return fail(st)

        st = self.s_account()
        if not st["ok"]:
            return fail(st)
        out["account"] = {"id": self.account["id"], "name": self.account.get("name")}

        st = self.s_login()
        if not st["ok"]:
            return fail(st)

        st = self.s_server()
        if not st["ok"]:
            return fail(st)
        out["server"] = {"id": self.server.get("serverId") or self.server.get("id"),
                         "name": self.server.get("name")}

        st = self.s_role()
        if not st["ok"]:
            return fail(st)
        out["role"] = {"id": self.role.get("characterId") or self.role.get("id"),
                       "name": self.role.get("name")}

        st = self.s_proxy()
        if not st["ok"]:
            return fail(st)

        st = self.s_verify()
        out.update(ok=st["ok"], stage=st["stage"],
                   error="" if st["ok"] else
                   (str(st.get("code", "")) + " " + str(st.get("message", ""))).strip())
        out["hint"] = st.get("hint", "") or ""
        out["elapsed"] = round(time.time() - t0, 2)
        return out


def join(account="Tester", server="布吉岛", role="", dry_run=False, verbose=True):
    return _Join(account, server, role, dry_run, verbose).run()



def main(argv=None):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="布吉岛一键进服（Fulcrum 真实接口）")
    ap.add_argument("--account", default="Tester")
    ap.add_argument("--server", default="布吉岛")
    ap.add_argument("--role", default="")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)

    if a.status:
        print(json.dumps({"fulcrum": alive(), "token_len": len(TOKEN),
                          "accounts": accounts(), "port_25565": port_open(),
                          "running": mcp("list_running_services")},
                         ensure_ascii=False, indent=2))
        return 0
    r = join(a.account, a.server, a.role, a.dry_run, verbose=not a.json)
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
    else:
        msg = "\n结果：%s 阶段=%s 耗时=%.1fs\n" % (
            "成功" if r["ok"] else "失败", r["stage"], r["elapsed"])
        if r["error"]:
            msg += "错误：" + r["error"] + "\n"
        if r.get("hint"):
            msg += "怎么办：" + r["hint"] + "\n"
        if r["ok"]:
            msg += "游戏连：" + r["local_server"] + "\n"
        print(msg)
    return 0 if r["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
