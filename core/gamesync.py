
import hashlib
import json
import os
import time
import urllib.parse
import urllib.request

BASE = "https://ntfy.sh"
UA = "OMC/1.0"
TIMEOUT = 8


def _h(s):
    return hashlib.md5(s.encode("utf-8")).hexdigest()[:12]


def inbox_topic(name):
    return "omc-ginv2-" + _h("omc-ginv2-v1|" + (name or "").strip().lower())


def inv_topic(me, peer):
    pair = sorted([(me or "").strip().lower(), (peer or "").strip().lower()])
    return "omc-ginv-" + _h("omc-ginv-v1|" + "|".join(pair))


def match_topic(game):
    return "omc-gmatch-" + _h("omc-gmatch-v1|" + (game or ""))


def room_topic(room):
    return "omc-game-" + _h("omc-game-v1|" + (room or ""))


def new_room():
    return _h(str(time.time()) + os.urandom(8).hex())


def _post(tp, payload, timeout=TIMEOUT):
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        BASE + "/" + tp, data=body, method="POST",
        headers={"Title": "OMC", "User-Agent": UA,
                 "Content-Type": "application/json; charset=utf-8"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return 200 <= r.getcode() < 300


def _pull(tp, since="40s", timeout=TIMEOUT, kinds=None):
    q = urllib.parse.urlencode({"poll": "1", "since": since})
    url = "%s/%s/json?%s" % (BASE, tp, q)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read().decode("utf-8", "replace")
    except Exception:
        return []
    out = []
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
            p = json.loads(item.get("message") or "{}")
        except Exception:
            continue
        if not isinstance(p, dict) or not p.get("t"):
            continue
        if kinds and p.get("t") not in kinds:
            continue
        p["_ts"] = int(item.get("time") or 0)
        p["_nid"] = item.get("id") or ""
        out.append(p)
    return out



def send_invite(me, peer, game, bet, room, timeout=TIMEOUT):
    if not me or not peer:
        return False, "还没登录或没选好友"
    try:
        _post(inbox_topic(peer),
              {"t": "inv", "f": me, "to": peer, "game": game,
               "bet": int(bet), "room": room}, timeout=timeout)
    except Exception as e:
        return False, "邀请没发出去：%s" % e
    return True, "邀请已发给 %s，等他在娱乐页点「接受」" % peer


def poll_inbox(me, since="60s", timeout=TIMEOUT):
    me_l = (me or "").strip().lower()
    if not me_l:
        return []
    rows = _pull(inbox_topic(me), since=since, timeout=timeout,
                 kinds=("inv", "ack"))
    out = []
    for r in rows:
        to_l = (r.get("to") or "").strip().lower()
        if to_l and to_l != me_l:
            continue
        f_l = (r.get("f") or "").strip().lower()
        if not f_l or f_l == me_l:
            continue
        out.append(r)
    return out


def poll_invite(me, peer, since="90s", timeout=TIMEOUT):
    return poll_inbox(me, since=since, timeout=timeout)


def send_ack(me, peer, room, yes, timeout=TIMEOUT):
    try:
        _post(inbox_topic(peer),
              {"t": "ack", "f": me, "to": peer, "room": room,
               "yes": 1 if yes else 0}, timeout=timeout)
        return True
    except Exception:
        return False



def join_pool(me, game, room, bet, timeout=TIMEOUT):
    try:
        _post(match_topic(game),
              {"t": "m", "f": me, "room": room, "game": game,
               "bet": int(bet)}, timeout=timeout)
        return True, ""
    except Exception as e:
        return False, "匹配没发出去：%s" % e


def poll_pool(game, me, room, since="20s", timeout=TIMEOUT, fresh=15):
    rows = _pull(match_topic(game), since=since, timeout=timeout, kinds=("m",))
    now = time.time()
    me_l = (me or "").strip().lower()
    out = []
    for r in rows:
        ts = int(r.get("_ts") or 0)
        if ts and now - ts > fresh:
            continue
        f = (r.get("f") or "").strip()
        if not f or f.lower() == me_l:
            continue
        if (r.get("room") or "") == room:
            continue
        out.append({"f": f, "room": r.get("room") or "",
                    "bet": int(r.get("bet") or 0)})
    return out


def match_round(me, game, my_room, bet, timeout=TIMEOUT):
    join_pool(me, game, my_room, bet, timeout=timeout)
    for r in poll_pool(game, me, my_room, timeout=timeout):
        if (r.get("room") or "") < (my_room or ""):
            send_room(r["room"], {"t": "join", "f": me, "to": r["f"],
                                  "room": r["room"], "game": game,
                                  "bet": int(bet)}, timeout=timeout)
            return r
    return None



def poll_all(snap, timeout=TIMEOUT):
    out = {"inv": [], "room": [], "matched": None, "err": ""}
    me = (snap.get("me") or "").strip()
    if not me:
        return out
    try:
        out["inv"] = poll_inbox(me, since=snap.get("inv_since") or "60s",
                                timeout=timeout)
    except Exception as e:
        out["err"] = "收件箱：%s" % e
    room = snap.get("room") or ""
    if room:
        try:
            out["room"] = poll_room(room, since=snap.get("room_since") or "25s",
                                    timeout=timeout)
        except Exception as e:
            out["err"] = "房间：%s" % e
    if snap.get("searching"):
        try:
            out["matched"] = match_round(me, snap.get("game") or "",
                                         snap.get("pool_room") or "",
                                         snap.get("bet") or 0, timeout=timeout)
        except Exception as e:
            out["err"] = "匹配：%s" % e
    return out



def send_room(room, payload, timeout=TIMEOUT):
    try:
        _post(room_topic(room), payload, timeout=timeout)
        return True
    except Exception:
        return False


def poll_room(room, since="25s", timeout=TIMEOUT):
    return _pull(room_topic(room), since=since, timeout=timeout)


def send_move(room, me, move, timeout=TIMEOUT):
    return send_room(room, {"t": "mv", "f": me, "m": move}, timeout=timeout)


def send_result(room, me, win, amt=0, timeout=TIMEOUT):
    return send_room(room, {"t": "res", "f": me, "win": int(win),
                            "amt": int(amt or 0)}, timeout=timeout)


def send_bye(room, me, timeout=TIMEOUT):
    return send_room(room, {"t": "bye", "f": me}, timeout=timeout)
