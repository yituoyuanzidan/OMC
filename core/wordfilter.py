
import re

WORDS = [

    "傻逼", "傻b", "沙比", "煞笔", "蠢货", "废物", "滚你妈的", "草泥马",
    "操你妈", "你妈的", "去死吧", "死全家", "贱人", "婊子", "杂种", "狗东西",
    "脑残", "智障", "弱智", "nmsl", "cnm", "tmd", "sb",

    "色情", "黄色网站", "裸聊", "约炮", "一夜情", "做爱", "口交", "自慰",
    "成人视频", "黄片", "av片", "嫖娼", "情趣用品",

    "加我微信", "扫码领", "免费领取皮肤", "免费送皮肤", "代充", "代练",
    "刷钻", "刷qb", "返利", "投资稳赚", "日赚", "兼职刷单", "内部渠道",
    "先交钱", "押金", "解冻费", "账号被骗", "官方客服让你",

    "卖号", "租号", "外挂", "透视", "自瞄", "赌博", "博彩", "洗钱",
    "毒品", "冰毒", "枪支", "炸药", "自制炸弹",
]


_PATTERN = None


def _pattern():
    global _PATTERN
    if _PATTERN is None:
        parts = sorted({w.lower() for w in WORDS}, key=len, reverse=True)
        _PATTERN = re.compile("|".join(re.escape(p) for p in parts),
                              re.IGNORECASE)
    return _PATTERN


def hit(text):
    t = str(text or "")
    if not t:
        return ""
    m = _pattern().search(t)
    return m.group(0) if m else ""


def mask(text, star="＊"):
    t = str(text or "")
    if not t:
        return t

    def rep(m):
        return star * len(m.group(0))

    return _pattern().sub(rep, t)


def check(text):
    w = hit(text)
    if not w:
        return False, str(text or "")
    return True, mask(text)


def enabled(config):
    try:
        v = config.get("filter_chat_words")
    except Exception:
        return True
    if v is None:
        return True
    return bool(v)
