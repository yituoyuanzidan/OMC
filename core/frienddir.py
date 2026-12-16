
import json
import time
import urllib.request

TOPIC = "omc-dir-9m3t7xw2q8rk"
BASE = "https://ntfy.sh"
UA = "OMC/1.0"
SINCE = "12h"
TIMEOUT = 10


def _post(payload, timeout=TIMEOUT):
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(BASE + "/" + TOPIC, data=body,
                                 headers={"Title": "OMC", "User-Agent": UA},
                                 method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return 200 <= r.getcode() < 300


def announce(name, uid, allow=True, status="launcher"):
    if not allow or not name:
        return False
    payload = {"t": "acc", "n": str(name)[:32], "u": str(uid)[:24],
               "ts": int(time.time()), "st": str(status or "launcher")[:12]}
    try:
        from core import avatar
        av = avatar.mini_b64(name)
        if av:
            payload["av"] = av
    except Exception:
        pass
    try:
        return _post(payload)
    except Exception:
        return False


def fetch(since=SINCE, timeout=TIMEOUT):
    url = "%s/%s/json?poll=1&since=%s" % (BASE, TOPIC, since)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read().decode("utf-8", "replace")
    seen = {}
    for line in raw.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            item = json.loads(line)
        except Exception:
            continue
        if item.get("event") and item.get("event") != "message":
            continue
        try:
            payload = json.loads(item.get("message") or "{}")
        except Exception:
            continue
        if payload.get("t") != "acc":
            continue
        uid = str(payload.get("u") or "").strip()
        name = str(payload.get("n") or "").strip()
        if not uid or not name:
            continue
        ts = int(payload.get("ts") or item.get("time") or 0)
        st = str(payload.get("st") or "launcher")[:12]
        av = str(payload.get("av") or "")
        if av:
            try:
                from core import avatar
                avatar.save_remote(name, av)
            except Exception:
                pass
        if uid not in seen or ts >= seen[uid]["ts"]:
            seen[uid] = {"name": name, "uid": uid, "ts": ts, "av": av, "st": st}
    return sorted(seen.values(), key=lambda x: -x["ts"])


def search(query, local_names=(), since=SINCE):
    q = (query or "").strip().lower()
    out = {}
    order = []

    def key_of(name):
        return (name or "").strip().lower()

    for name in local_names or ():
        name = (name or "").strip()
        if not name:
            continue
        if q and q not in name.lower():
            continue
        k = key_of(name)
        if not k or k in out:
            continue
        out[k] = {"name": name, "uid": "", "src": "本机", "ts": 0,
                  "st": "launcher"}
        order.append(k)
    try:
        for row in fetch(since=since):
            nm = (row.get("name") or "").strip()
            if not nm:
                continue
            if q and q not in nm.lower():
                continue
            k = key_of(nm)
            if not k:
                continue
            if k in out:
                prev = out[k]
                if not prev.get("uid"):
                    prev["uid"] = row.get("uid") or ""
                prev["src"] = ("本机/在线" if prev["src"] == "本机"
                               else "在线目录")

                prev["name"] = nm
                if int(row.get("ts") or 0) > int(prev.get("ts") or 0):
                    prev["ts"] = int(row.get("ts") or 0)
                    prev["st"] = row.get("st") or "launcher"
                continue
            out[k] = {"name": nm, "uid": row.get("uid") or "", "src": "在线目录",
                      "ts": int(row.get("ts") or 0),
                      "st": row.get("st") or "launcher"}
            order.append(k)
    except Exception:
        pass
    rows = [out[k] for k in order]
    rows.sort(key=lambda x: -int(x.get("ts") or 0))
    return rows
