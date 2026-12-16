
try:


    from PySide6.QtMultimedia import QMediaPlayer
    IMPORT_ERROR = ""
    HAS_MEDIA = True
except Exception as _e:
    QMediaPlayer = None
    HAS_MEDIA = False
    IMPORT_ERROR = "%s: %s" % (type(_e).__name__, _e)


QT6_MEDIA = bool(HAS_MEDIA and hasattr(QMediaPlayer, "setSource"))

_MEDIA_CONTENT = None


def _media_content_cls():
    global _MEDIA_CONTENT
    if _MEDIA_CONTENT is not None:
        return _MEDIA_CONTENT
    for mod in ("PySide2.QtMultimedia", "PySide6.QtMultimedia"):
        try:
            m = __import__(mod, fromlist=["QMediaContent"])
        except Exception:
            continue
        cls = getattr(m, "QMediaContent", None)
        if cls is not None:
            _MEDIA_CONTENT = cls
            break
    return _MEDIA_CONTENT


def make_player(parent=None):
    if not HAS_MEDIA:
        return None
    return QMediaPlayer(parent) if parent is not None else QMediaPlayer()


def make_audio(player, parent=None, volume=0.6):
    if not HAS_MEDIA or player is None:
        return None
    v = max(0.0, min(1.0, float(volume)))
    if QT6_MEDIA:
        from PySide6.QtMultimedia import QAudioOutput
        out = QAudioOutput(parent) if parent is not None else QAudioOutput()
        out.setVolume(v)
        player.setAudioOutput(out)
        return out
    try:
        player.setVolume(int(round(v * 100)))
    except Exception:
        pass
    return None


def set_source(player, url):
    if player is None:
        return
    if QT6_MEDIA:
        player.setSource(url)
        return
    cls = _media_content_cls()
    try:
        player.setMedia(cls(url) if cls is not None else None)
    except Exception:
        pass


def infinite_loops():
    return getattr(QMediaPlayer, "Infinite", -1)


def set_loops(player, loops):
    if player is None:
        return
    try:
        player.setLoops(int(loops))
    except Exception:
        pass


def set_volume(player, audio, v01):
    v = max(0.0, min(1.0, float(v01)))
    if audio is not None:
        audio.setVolume(v)
    elif player is not None:
        try:
            player.setVolume(int(round(v * 100)))
        except Exception:
            pass


def set_muted(player, audio, muted):
    if audio is not None:
        audio.setMuted(bool(muted))
    elif player is not None:
        try:
            player.setMuted(bool(muted))
        except Exception:
            pass


def is_muted(player, audio):
    try:
        if audio is not None:
            return bool(audio.isMuted())
        if player is not None:
            return bool(player.isMuted())
    except Exception:
        pass
    return False


def connect_state(player, slot):
    if player is None:
        return
    for name in ("playbackStateChanged", "stateChanged"):
        sig = getattr(player, name, None)
        if sig is None:
            continue
        try:
            sig.connect(slot)
            return
        except Exception:
            continue


def connect_error(player, slot):
    if player is None:
        return
    for name in ("errorOccurred", "error"):
        sig = getattr(player, name, None)
        if sig is None:
            continue
        try:
            sig.connect(slot)
            return
        except Exception:
            continue


def playing_state():
    return getattr(QMediaPlayer, "PlayingState", 1)


def end_of_media():
    return getattr(QMediaPlayer, "EndOfMedia", 7)
