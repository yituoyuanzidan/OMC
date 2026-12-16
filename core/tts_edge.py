
from __future__ import annotations

import asyncio
import os
import tempfile
import threading


STYLE_VOICE = {
    "xiaokuang": ("zh-CN-YunxiaNeural", "+24%", "+4Hz"),
}

EXTRA_VOICES = {
    "xiaoxiao": ("zh-CN-XiaoxiaoNeural", "+4%", "+0Hz"),
    "xiaoyi": ("zh-CN-XiaoyiNeural", "+6%", "+2Hz"),
    "yunxi": ("zh-CN-YunxiNeural", "+4%", "-2Hz"),
    "yunjian": ("zh-CN-YunjianNeural", "+2%", "-4Hz"),
    "yunyang": ("zh-CN-YunyangNeural", "+2%", "+0Hz"),
    "xiaobei": ("zh-CN-liaoning-XiaobeiNeural", "+4%", "+2Hz"),
    "xiaoni": ("zh-CN-shaanxi-XiaoniNeural", "+4%", "+2Hz"),
}

_OK = None
_LOCK = threading.Lock()


def available() -> bool:
    global _OK
    if _OK is not None:
        return _OK
    try:
        import edge_tts
        _OK = True
    except Exception:
        _OK = False
    return _OK


def _run_async(coro, timeout=30):
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)

    box = {}

    def worker():
        try:
            box["v"] = asyncio.run(coro)
        except Exception as e:
            box["e"] = e

    t = threading.Thread(target=worker, daemon=True)
    t.start()
    t.join(timeout)
    if "e" in box:
        raise box["e"]
    return box.get("v")


def _synth_mp3(text: str, voice: str, rate: str, pitch: str, out_mp3: str) -> None:
    import edge_tts

    async def go():
        c = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch)
        await c.save(out_mp3)

    _run_async(go())


def _mp3_to_wav(mp3_path: str, wav_path: str, volume: float = 1.0, rate: int = 24000) -> bool:
    try:
        import av
        import numpy as np
        import wave
    except Exception:
        return False
    try:
        chunks = []
        with av.open(mp3_path) as container:
            stream = container.streams.audio[0]
            res = av.AudioResampler(format="s16", layout="mono", rate=rate)
            for packet in container.demux(stream):
                for frame in packet.decode():
                    for out in res.resample(frame):
                        arr = out.to_ndarray()
                        chunks.append(arr.reshape(-1))
        if not chunks:
            return False
        pcm = np.concatenate(chunks).astype(np.int16)
        if volume and abs(volume - 1.0) > 1e-3:
            pcm = np.clip(pcm.astype(np.float32) * volume, -32768, 32767).astype(np.int16)
        with wave.open(wav_path, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(rate)
            w.writeframes(pcm.tobytes())
        return True
    except Exception:
        return False


def _cache_dir() -> str:
    try:
        from .platform_utils import data_dir
        d = os.path.join(data_dir(), "tts_cache")
    except Exception:
        d = os.path.join(os.path.expanduser("~"), ".simple_mc_launcher", "tts_cache")
    try:
        os.makedirs(d, exist_ok=True)
    except Exception:
        return ""
    return d


def _cache_key(text: str, style: str, rate: str = "") -> str:
    import hashlib
    h = hashlib.sha1(("%s|%s|%s" % (style, rate, text)).encode("utf-8")).hexdigest()[:20]
    return h


def render_wav(text: str, style: str = "xiaokuang", volume: int = 100,
               out_path: str = "", mood: float = 0.0) -> bool:
    text = (text or "").strip()
    if not text or not out_path:
        return False
    if not available():
        return False
    voice, rate, pitch = STYLE_VOICE.get(style, EXTRA_VOICES.get(style, STYLE_VOICE["xiaokuang"]))

    try:
        base = int(str(rate).replace("%", "").replace("+", "")) if rate else 0
    except Exception:
        base = 0
    base += int(max(-6, min(6, (mood or 0) * 4)))
    rate_s = "%+d%%" % base


    cdir = _cache_dir()
    if cdir:
        hit = os.path.join(cdir, _cache_key(text, style, rate_s) + ".wav")
        if os.path.isfile(hit) and os.path.getsize(hit) > 1000:
            try:
                import shutil as _sh
                _sh.copyfile(hit, out_path)
                return True
            except Exception:
                pass

    mp3 = out_path + ".mp3"
    try:
        with _LOCK:
            _synth_mp3(text, voice, rate_s, pitch, mp3)
        ok = _mp3_to_wav(mp3, out_path, volume / 100.0)
        if ok and cdir:
            try:
                import shutil as _sh
                _sh.copyfile(out_path, os.path.join(cdir, _cache_key(text, style, rate_s) + ".wav"))
            except Exception:
                pass
        return ok
    except Exception:
        return False
    finally:
        try:
            os.remove(mp3)
        except Exception:
            pass


if __name__ == "__main__":
    import time
    out = os.path.join(tempfile.gettempdir(), "omc_edge_test.wav")
    t = time.perf_counter()
    ok = render_wav("我是小矿，这个声音听得清吗？今天想玩点什么？", "xiaokuang", 100, out)
    print("available:", available(), "ok:", ok, "ms:", round((time.perf_counter() - t) * 1000),
          "size:", os.path.getsize(out) if ok else 0)
