
import json
import re
import ssl
import urllib.parse
import urllib.request

TIMEOUT = 10

COUNTRIES = ("HK", "US")
PAGE_SIZE = 25


FETCH_SIZE = 120
_CACHE_LIMIT = 8

_CTX = ssl.create_default_context()
_CTX.check_hostname = False
_CTX.verify_mode = ssl.CERT_NONE

_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
       "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")





_OPENER = None


def _opener():
    global _OPENER
    if _OPENER is None:
        _OPENER = urllib.request.build_opener(
            urllib.request.ProxyHandler({}),
            urllib.request.HTTPSHandler(context=_CTX))
    return _OPENER


_CACHE = {}
_LAST_COUNTRY = [None]


def _open(req, timeout):
    return _opener().open(req, timeout=timeout)


def _fetch(keyword, country, offset, limit):
    url = ("https://itunes.apple.com/search?term=%s&media=music&entity=song"
           "&limit=%d&offset=%d" % (urllib.parse.quote(keyword), limit, offset))
    if country:
        url += "&country=" + country
    req = urllib.request.Request(url, headers={"User-Agent": _UA})
    with _open(req, TIMEOUT) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def _parse(raw):
    out = []
    for x in raw.get("results") or []:
        name = (x.get("trackName") or "").strip()
        if not name:
            continue
        preview = (x.get("previewUrl") or "").strip()
        row = {
            "id": x.get("trackId"),
            "name": name,
            "artist": (x.get("artistName") or "").strip(),
            "album": (x.get("collectionName") or "").strip(),
            "ms": int(x.get("trackTimeMillis") or 0),
            "preview": preview,
            "cover": (x.get("artworkUrl100") or "").strip(),
            "page_url": (x.get("trackViewUrl") or "").strip(),
        }
        out.append(row)
    return out


def _dedupe(rows):
    seen = set()
    out = []
    for r in rows:
        key = r.get("id") or (r["name"].lower(), r["artist"].lower())
        if key in seen:
            continue
        seen.add(key)
        out.append(r)
    return out


def _all_rows(keyword, country):
    key = (country, keyword)
    if key in _CACHE:
        return _CACHE[key]
    raw = _fetch(keyword, country, 0, FETCH_SIZE)
    rows = _dedupe(_parse(raw))
    if len(_CACHE) >= _CACHE_LIMIT:
        _CACHE.clear()
    _CACHE[key] = rows
    return rows





NETEASE_SEARCH = ("https://music.163.com/api/cloudsearch/pc"
                  "?s=%s&type=1&limit=%d&offset=0")
NETEASE_STREAM = "https://music.163.com/song/media/outer/url?id=%s.mp3"


def _norm(text):
    s = (text or "").lower()
    s = re.sub(r"[（(\[【].*?[）)\]】]", "", s)
    s = re.sub(r"[\s\-_·,.'\"!?~:;+&/]", "", s)
    return s.strip()


def _https(url):
    url = (url or "").strip()
    if url.startswith("http://"):
        return "https://" + url[7:]
    return url


def _netease_rows(keyword, limit=30):
    url = NETEASE_SEARCH % (urllib.parse.quote(keyword), limit)
    req = urllib.request.Request(url, headers={
        "User-Agent": _UA, "Referer": "https://music.163.com/"})
    try:
        with _open(req, 8) as r:
            raw = json.loads(r.read().decode("utf-8", "replace"))
    except Exception:
        return []
    songs = (raw.get("result") or {}).get("songs") or []
    out = []
    for s in songs:
        sid = s.get("id")
        if not sid:
            continue
        artists = s.get("artists") or s.get("ar") or []
        album = s.get("album") or s.get("al") or {}
        out.append({
            "id": sid,
            "name": (s.get("name") or "").strip(),
            "artist": ", ".join((a.get("name") or "") for a in artists
                                if isinstance(a, dict)).strip(),
            "album": (album.get("name") or "").strip(),
            "cover": _https(album.get("picUrl") or ""),
            "ms": int(s.get("duration") or s.get("dt") or 0),
            "url": NETEASE_STREAM % sid,
        })
    return out


def _netease_row(x):
    return {
        "id": "ne-%s" % x["id"],
        "name": x["name"],
        "artist": x["artist"],
        "album": x.get("album") or "",
        "ms": x.get("ms") or 0,
        "preview": "",
        "full_id": x["id"],
        "full_url": x["url"],
        "cover": x.get("cover") or "",
        "page_url": "https://music.163.com/song?id=%s" % x["id"],
    }


def attach_full(rows, keyword):
    if not rows:
        return rows
    try:
        cands = _netease_rows(keyword)
    except Exception:
        cands = []
    if not cands:
        return rows
    for r in rows:
        nm, ar = _norm(r.get("name")), _norm(r.get("artist"))
        best = None
        for c in cands:
            cn, ca = _norm(c["name"]), _norm(c["artist"])
            if not cn or not nm:
                continue
            if cn != nm and cn not in nm and nm not in cn:
                continue

            if r.get("ms") and c["ms"] and abs(r["ms"] - c["ms"]) > 12000:
                continue
            score = 2 if (ca and ar and (ca in ar or ar in ca)) else 0
            if best is None or score > best[0]:
                best = (score, c)
        if best is not None and best[0] > 0:
            r["full_id"] = best[1]["id"]
            r["full_url"] = best[1]["url"]
            r["fullms"] = best[1]["ms"]
    return rows


def search(keyword, page=1, limit=PAGE_SIZE):
    keyword = (keyword or "").strip()
    if not keyword:
        return {"rows": [], "page": 1, "has_more": False,
                "country": "", "error": "搜索词是空的"}
    page = max(1, int(page or 1))
    start = (page - 1) * limit


    try:
        nr = _netease_rows(keyword, 60)
    except Exception:
        nr = []
    if nr:
        rows = [_netease_row(x) for x in nr]
        part = rows[start:start + limit]
        if part:
            return {"rows": part, "page": page,
                    "has_more": (start + limit) < len(rows),
                    "country": "网易云", "error": ""}

    order = COUNTRIES
    if page > 1 and _LAST_COUNTRY[0]:
        order = (_LAST_COUNTRY[0],) + tuple(c for c in COUNTRIES
                                           if c != _LAST_COUNTRY[0])

    last_err = ""
    for country in order:
        try:
            rows = _all_rows(keyword, country)
        except Exception as e:
            last_err = "%s：%s" % (country, e)
            continue
        if not rows:
            continue
        part = rows[start:start + limit]
        if not part:
            if page > 1:

                return {"rows": [], "page": page, "has_more": False,
                        "country": country, "error": "没有下一页了"}
            continue
        if page == 1:
            _LAST_COUNTRY[0] = country
        return {"rows": part, "page": page,
                "has_more": (start + limit) < len(rows),
                "country": country, "error": ""}
    return {"rows": [], "page": page, "has_more": False, "country": "",
            "error": last_err or "这个关键词没搜到（换个写法试试，比如只写歌名）"}
