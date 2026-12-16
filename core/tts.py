
import base64
import json
import os
import random
import re
import shutil
import struct
import subprocess
import tempfile
import threading
import wave

_LOCK = threading.Lock()





_PS51 = r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe"


def _ps_winrt():
    if os.name == "nt" and os.path.isfile(_PS51):
        return _PS51
    return _ps()








_DAEMON_PS = r'''$ErrorActionPreference = "Continue"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
Add-Type -AssemblyName System.Runtime.WindowsRuntime
[void][Windows.Media.SpeechSynthesis.SpeechSynthesizer, Windows.Media, ContentType = WindowsRuntime]
[void][Windows.Storage.Streams.DataReader, Windows.Storage.Streams, ContentType = WindowsRuntime]
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
  $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and
  $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Await($op, $type) {
  $m = $asTask.MakeGenericMethod($type)
  $t = $m.Invoke($null, @($op))
  [void]$t.Wait(-1)
  $t.Result
}
$syn = New-Object Windows.Media.SpeechSynthesis.SpeechSynthesizer
[Console]::Out.WriteLine("READY")
[Console]::Out.Flush()
while ($true) {
  $line = [Console]::In.ReadLine()
  if ($null -eq $line -or $line -eq "QUIT") { break }
  $f = $line.Split("`t")
  if ($f.Count -lt 2) { [Console]::Out.WriteLine("ERR"); [Console]::Out.Flush(); continue }
  if ($f[0] -eq "VOICE") {
    $pick = [Windows.Media.SpeechSynthesis.SpeechSynthesizer]::AllVoices | Where-Object { $_.DisplayName -eq $f[1] } | Select-Object -First 1
    if ($pick) { $syn.Voice = $pick; [Console]::Out.WriteLine("OK") }
    else { [Console]::Out.WriteLine("ERR voice") }
    [Console]::Out.Flush()
    continue
  }
  if ($f[0] -eq "SAY" -and $f.Count -ge 3) {
    $out = $f[1]
    try {
      $ssml = [System.Text.Encoding]::UTF8.GetString([System.Convert]::FromBase64String($f[2]))
      $st = Await $syn.SynthesizeSsmlToStreamAsync($ssml) ([Windows.Media.SpeechSynthesis.SpeechSynthesisStream])
      $reader = New-Object Windows.Storage.Streams.DataReader($st.GetInputStreamAt(0))
      [void](Await $reader.LoadAsync([uint32]$st.Size) ([uint32]))
      $bytes = New-Object byte[] ([int]$st.Size)
      $reader.ReadBytes($bytes)
      [System.IO.File]::WriteAllBytes($out, $bytes)
      [Console]::Out.WriteLine("OK")
    } catch {
      $msg = ($_.Exception.Message -replace "`r", " " -replace "`n", " ")
      [Console]::Out.WriteLine("ERR " + $msg)
    }
    [Console]::Out.Flush()
    continue
  }
  [Console]::Out.WriteLine("ERR")
  [Console]::Out.Flush()
}
'''


class _Daemon:

    def __init__(self):
        self.p = None
        self.voice = ""
        self.lock = threading.Lock()
        self.sp = ""
        self.idle = None
        self.off = False


    def alive(self):
        return self.p is not None and self.p.poll() is None

    def start(self):
        if self.off:
            return False
        if self.alive():
            return True
        try:
            fd, sp = tempfile.mkstemp(suffix=".ps1", prefix="omc_tts_d_")
            os.close(fd)
            with open(sp, "w", encoding="utf-8-sig") as f:
                f.write(_DAEMON_PS)
            self.sp = sp
            self.p = subprocess.Popen(
                [_ps_winrt(), "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", sp],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL, text=True, encoding="utf-8",
                bufsize=1, creationflags=_flags())
            self.voice = ""


            if self._read(12) == "READY":
                return True
            self.off = True
            self.stop()
            return False
        except Exception:
            self.off = True
            self.stop()
            return False

    def stop(self):
        try:
            if self.p is not None:
                self.p.stdin.write("QUIT\n")
                self.p.stdin.flush()
        except Exception:
            pass
        try:
            if self.p is not None:
                self.p.terminate()
        except Exception:
            pass
        try:
            if self.sp and os.path.isfile(self.sp):
                os.remove(self.sp)
        except Exception:
            pass
        self.p, self.sp, self.voice = None, "", ""
        return True

    def _read(self, timeout=25):
        if self.p is None:
            return ""
        box = {}

        def rd():
            try:
                box["v"] = self.p.stdout.readline()
            except Exception:
                box["v"] = ""

        t = threading.Thread(target=rd, daemon=True)
        t.start()
        t.join(timeout)
        if t.is_alive():
            return ""
        return (box.get("v") or "").strip()

    def _idle_timer(self, seconds=180):
        try:
            if self.idle is not None:
                self.idle.cancel()
        except Exception:
            pass
        self.idle = threading.Timer(seconds, self.stop)
        self.idle.daemon = True
        self.idle.start()


    def say(self, ssml, voice, path, timeout=30):
        with self.lock:
            if not self.start():
                return False
            try:
                if voice and voice != self.voice:
                    self.p.stdin.write("VOICE\t%s\n" % voice)
                    self.p.stdin.flush()
                    if not self._read(timeout).startswith("OK"):
                        return False
                    self.voice = voice
                payload = base64.b64encode(ssml.encode("utf-8")).decode("ascii")
                self.p.stdin.write("SAY\t%s\t%s\n" % (path.replace("\\", "/"), payload))
                self.p.stdin.flush()
                r = self._read(timeout)
                ok = (r == "OK" and os.path.isfile(path)
                      and os.path.getsize(path) > 2000)
                self._idle_timer()
                return ok
            except Exception:
                self.stop()
                return False


_DAEMON = _Daemon()






_OC = {"ok": None, "voices": [], "tried": False, "n": 0}

_OC_PROBE = r'''$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
Add-Type -AssemblyName System.Runtime.WindowsRuntime
[void][Windows.Media.SpeechSynthesis.SpeechSynthesizer, Windows.Media, ContentType = WindowsRuntime]
$all = [Windows.Media.SpeechSynthesis.SpeechSynthesizer]::AllVoices
foreach ($v in $all) { Write-Output ($v.Language + "|" + $v.DisplayName + "|" + $v.Gender) }
'''

_OC_SYNTH = r'''$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Runtime.WindowsRuntime
[void][Windows.Media.SpeechSynthesis.SpeechSynthesizer, Windows.Media, ContentType = WindowsRuntime]
[void][Windows.Storage.Streams.DataReader, Windows.Storage.Streams, ContentType = WindowsRuntime]
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
  $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and
  $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Await($op, $type) {
  $m = $asTask.MakeGenericMethod($type)
  $t = $m.Invoke($null, @($op))
  [void]$t.Wait(-1)
  $t.Result
}
$syn = New-Object Windows.Media.SpeechSynthesis.SpeechSynthesizer
$pick = [Windows.Media.SpeechSynthesis.SpeechSynthesizer]::AllVoices | Where-Object { $_.DisplayName -eq '__VOICE__' } | Select-Object -First 1
if ($pick) { $syn.Voice = $pick }
$ssml = @'
__SSML__
'@
$st = Await $syn.SynthesizeSsmlToStreamAsync($ssml) ([Windows.Media.SpeechSynthesis.SpeechSynthesisStream])
$reader = New-Object Windows.Storage.Streams.DataReader($st.GetInputStreamAt(0))
[void](Await $reader.LoadAsync([uint32]$st.Size) ([uint32]))
$bytes = New-Object byte[] ([int]$st.Size)
$reader.ReadBytes($bytes)
[System.IO.File]::WriteAllBytes('__OUT__', $bytes)
'''




_NN_NAMES = ("xiaoxiao", "xiaoyi", "yunxi", "yunjian", "yunyang", "yunye",
             "neural", "natural")
_PREF_NAMES = ("yaoyao", "huihui", "kangkang")





VOICE_STYLES = [
    ("xiaokuang", "小矿", "zh", -1, 1.00, "平常说话，句读清楚"),
    ("guan", "关闭声音", "-", 0, 1.00, "只看文字，不出声"),
]



_BREAK_MS = {
    "。": 180, "！": 190, "？": 190, ".": 170, "!": 180, "?": 180,
    "；": 120, ";": 115, "，": 85, ",": 80, "、": 55, "：": 80, ":": 75,
    "\n": 220,
}







_TONES = (
    ("joy", ("太棒", "好棒", "厉害", "牛啊", "真牛", "爽", "哈哈", "嘻嘻", "耶",
             "赢了", "成了", "成功", "搞定", "太帅", "绝了", "喜欢", "开心",
             "高兴", "走起", "起飞", "好玩", "稳了", "舒服"),
     0, 1.05, 1.02),
    ("sad", ("唉", "算了", "可惜", "没成", "失败", "崩了", "没了", "遗憾",
             "对不起", "抱歉", "难过", "难受", "心疼", "不怪你", "下次吧",
             "白干了", "凉了", "烦人"),
     0, 0.95, 0.94),
    ("angry", ("怎么又", "气死", "凭什么", "废话", "快点", "别磨", "又坏",
               "又来", "受够", "什么鬼", "搞什么", "服了"),
     10, 1.02, 1.06),
    ("soft", ("别急", "没事", "慢慢", "放心", "我在", "加油", "不着急",
              "陪你", "歇会", "别慌", "有我在", "不要紧", "慢慢来"),
     -10, 1.00, 0.93),
    ("surprise", ("哇", "居然", "竟然", "没想到", "真的吗", "天啊", "神了",
                  "不可思议", "我去"),
     0, 1.07, 1.03),
    ("ask", ("吗", "呢", "怎么", "为什么", "是不是", "要不要", "哪个", "啥"),
     0, 1.03, 1.00),
)


def detect_tone(text):
    t = (text or "").strip()
    plain = {"tag": "plain", "rate": 0, "k": 1.0, "vol": 1.0}
    if not t:
        return plain
    best, score = plain, 0
    for tag, words, rate, k, vol in _TONES:
        n = sum(1 for w in words if w in t)
        if n > score:
            score = n
            best = {"tag": tag, "rate": rate, "k": k, "vol": vol}
    if score == 0:
        return plain

    bangs = t.count("！") + t.count("!")
    if bangs >= 2 and best["k"] > 1.0:
        best["k"] = min(1.09, best["k"] + 0.02)

    if t.endswith(("？", "?")) and best["k"] < 1.02:
        best["k"] = 1.03
    return best


def backend():
    try:
        from .config import Config
        v = str(Config().get("tts_backend") or "auto").strip().lower()
        return v if v in ("auto", "edge", "winrt") else "auto"
    except Exception:
        return "auto"


def style_of(key):
    for row in VOICE_STYLES:
        if row[0] == key:
            return row
    return VOICE_STYLES[0]


def available():
    if os.name != "nt":
        return False
    return bool(shutil.which("powershell") or shutil.which("pwsh"))


def _ps():
    return shutil.which("powershell") or shutil.which("pwsh")


def _flags():
    return (subprocess.CREATE_NO_WINDOW
            if hasattr(subprocess, "CREATE_NO_WINDOW") else 0)


def voices():
    if not available():
        return []
    try:
        script = ("Add-Type -AssemblyName System.Speech;"
                  "(New-Object System.Speech.Synthesis.SpeechSynthesizer)"
                  ".GetInstalledVoices() | ForEach-Object "
                  "{ $_.VoiceInfo.Culture.Name + ' ' + $_.VoiceInfo.Name }")
        out = subprocess.run([_ps_winrt(), "-NoProfile", "-Command", script],
                             capture_output=True, timeout=20,
                             creationflags=_flags()).stdout
        txt = out.decode("utf-8", "replace")
        return [ln.strip() for ln in txt.splitlines() if ln.strip()]
    except Exception:
        return []


def _voice_for(lang):
    want = "zh-CN" if lang != "en" else "en-US"
    for n in voices():
        if want in n:
            return n.split(" ", 1)[-1].strip()
    return ""


def _xml_escape(s):
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))



_CN_SPACE = re.compile(r"([\u4e00-\u9fff，。！？；：、）])\s+([\u4e00-\u9fff])")


def _clean(text):
    t = (text or "")
    t = re.sub(r"[*#`>_\[\]|]", "", t)
    t = re.sub(r"（[^）]*）|\([^)]*\)", "", t)
    t = t.replace("——", "，").replace("—", "，").replace("–", "，")
    t = t.replace("「", "").replace("」", "").replace("“", "").replace("”", "")
    t = _CN_SPACE.sub(r"\1\2", t)
    t = re.sub(r"\n+", "\n", t)
    return t.strip()


def _ssml(text, rate_pct):
    parts = []
    buf = ""
    for ch in text:
        buf += ch
        if ch in _BREAK_MS:
            parts.append((buf, _BREAK_MS[ch]))
            buf = ""
    if buf:
        parts.append((buf, 0))
    body = ""
    for seg, br in parts:
        seg = seg.strip()
        if not seg:
            continue
        body += _xml_escape(seg)
        if br:
            body += '<break time="%dms"/>' % int(br)
    rate = max(-60, min(60, int(float(rate_pct) * 8)))
    return ('<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" '
            'xml:lang="zh-CN"><prosody rate="%+d%%">%s</prosody></speak>'
            % (rate, body))


def _synth(text, rate_pct, voice, volume, path):
    safe = text.replace("'", "”").replace("\n", "，")[:600]
    ssml = _ssml(safe, rate_pct).replace("'", "''")
    head = (
        "Add-Type -AssemblyName System.Speech;"
        "$s=New-Object System.Speech.Synthesis.SpeechSynthesizer;"
        "$s.Volume=%d;"
        "%s"
        "$s.SetOutputToWaveFile('%s');"
        % (int(volume),
           ("$s.SelectVoice('%s');" % voice) if voice else "",
           path.replace("\\", "\\\\"))
    )
    body = "try{ $s.SpeakSsml('%s') }catch{ $s.Rate=%d; $s.Speak('%s') };" % (
        ssml, int(rate_pct), safe.replace("'", "''"))
    subprocess.run([_ps_winrt(), "-NoProfile", "-NonInteractive", "-Command",
                    head + body + "; $s.Dispose()"],
                   capture_output=True, timeout=90,
                   creationflags=_flags())


def _sentences(text, limit=9):
    parts = []
    buf = ""
    for ch in text:
        buf += ch
        if ch in "。！？；\n":
            if buf.strip():
                parts.append(buf.strip())
            buf = ""
    if buf.strip():
        parts.append(buf.strip())


    split = []
    for p in parts:
        if len(p) > 40 and ("，" in p or "," in p):
            half = len(p) // 2
            at = -1
            for i, ch in enumerate(p):
                if ch in "，," and 8 <= i <= len(p) - 8:
                    if at < 0 or abs(i - half) < abs(at - half):
                        at = i + 1
            if at > 0:
                split.append(p[:at].strip())
                split.append(p[at:].strip())
                continue
        split.append(p)
    parts = [p for p in split if p]
    if len(parts) > limit:
        merged, cur = [], ""
        for p in parts:
            if cur and len(cur) + len(p) > 70:
                merged.append(cur)
                cur = p
            else:
                cur += p
        if cur:
            merged.append(cur)
        parts = merged[:limit]
    return parts or [text[:600]]


def _wav_info(path):
    with wave.open(path, "rb") as w:
        return (w.getnchannels(), w.getsampwidth(), w.getframerate(),
                w.readframes(w.getnframes()))


def _join_wavs(paths, gaps, out):
    try:
        nch, sw, fr, head = _wav_info(paths[0])
        if not isinstance(gaps, (list, tuple)):
            gaps = [gaps] * (len(paths) - 1)
        frames = [head]
        for i, p in enumerate(paths):
            info = _wav_info(p)
            if info[:3] != (nch, sw, fr):
                return False
            frames.append(info[3])
            if i + 1 < len(paths):
                g = int(gaps[i]) if i < len(gaps) else 170
                silent = _gap_frames(nch, sw, fr, g)
                frames.append(silent)
        with wave.open(out, "wb") as nw:
            nw.setnchannels(nch)
            nw.setsampwidth(sw)
            nw.setframerate(fr)
            nw.writeframes(b"".join(frames))
        return os.path.getsize(out) > 2000
    except Exception:
        return False




def _gap_frames(nch, sw, fr, gms):
    n = max(1, int(fr * gms / 1000.0))
    if gms < 180 or sw != 2:
        return b"\x00" * (sw * nch * n)
    breath = max(1, int(n * 0.42))
    vals = []
    prev = [0] * nch
    seed = (gms * 131 + n) & 0x7fffffff
    for i in range(n):
        if i < breath:
            env = (i / (breath * 0.35)) if i < breath * 0.35 else \
                  ((breath - i) / (breath * 0.65))
            env = max(0.0, min(1.0, env))
            seed = (seed * 1103515245 + 12345) & 0x7fffffff
            raw = ((seed >> 16) % 2001 - 1000) * 0.5 * env
            for c in range(nch):
                prev[c] = prev[c] + 0.35 * (raw - prev[c])
                vals.append(int(prev[c]))
        else:
            vals.extend([0] * nch)
    return b"".join(struct.pack("<h", max(-32768, min(32767, v))) for v in vals)


def _normalize(path, peak=0.90, fade_ms=30):
    try:
        nch, fr, samples = _read_wav(path)
    except Exception:
        return
    if not samples:
        return
    mx = max((abs(v) for v in samples), default=0)
    if mx > 0:
        gain = min(4.0, (peak * 32767) / float(mx))
        samples = [int(v * gain) for v in samples]
    fade = min(len(samples) // 2, int(fr * fade_ms / 1000.0) * nch)
    for i in range(fade):
        g = i / float(fade)
        samples[i] = int(samples[i] * g)
        samples[-1 - i] = int(samples[-1 - i] * g)
    try:
        with wave.open(path, "wb") as nw:
            nw.setnchannels(nch)
            nw.setsampwidth(2)
            nw.setframerate(fr)
            nw.writeframes(struct.pack("<%dh" % len(samples), *samples))
    except Exception:
        pass


def _gap_of(sentence):
    s = (sentence or "").rstrip()
    if not s:
        return 170
    c = s[-1]
    if c in "。":
        return 300
    if c in "！？!?":
        return 330
    if c in "；;":
        return 210
    if c in "，,":
        return 160
    if c in "…":
        return 340
    return 190



_SENT_K = (1.000, 0.972, 1.024, 0.985, 1.014)


def _sentence_k(sentence, base_k, idx):
    s = (sentence or "").rstrip()
    c = s[-1] if s else ""
    if c in "？?":
        factor = 1.032
    elif c in "！!":
        factor = 1.018
    elif c in "…":
        factor = 0.990
    else:
        factor = _SENT_K[idx % len(_SENT_K)]
    k = base_k * factor


    k *= (1.008 - 0.008 * min(idx, 5))
    return max(0.86, min(1.24, k))


def _trim_silence(src, dst, th=40, keep_ms=15):
    try:
        nch, fr, samples = _read_wav(src)
        if not samples or nch < 1:
            raise ValueError
    except Exception:
        try:
            shutil.copyfile(src, dst)
        except Exception:
            pass
        return dst
    n = len(samples) // nch
    keep = int(fr * keep_ms / 1000.0)
    i0 = 0
    while i0 < n:
        if abs(samples[i0 * nch]) >= th:
            break
        i0 += 1
    i0 = max(0, i0 - keep)
    i1 = n
    while i1 > i0 + 1:
        if abs(samples[(i1 - 1) * nch]) >= th:
            break
        i1 -= 1
    i1 = min(n, i1 + keep)
    try:
        with wave.open(dst, "wb") as nw:
            nw.setnchannels(nch)
            nw.setsampwidth(2)
            nw.setframerate(fr)
            nw.writeframes(struct.pack("<%dh" % ((i1 - i0) * nch),
                                       *samples[i0 * nch:i1 * nch]))
    except Exception:
        try:
            shutil.copyfile(src, dst)
        except Exception:
            pass
    return dst


def _synth_joined(segs, rate, voice, volume, out, tmpdir, base_k=1.0):
    files = []
    gaps = []
    try:
        for i, s in enumerate(segs):
            p = os.path.join(tmpdir, "omc_seg_%d_%d.wav" % (os.getpid(), i))
            t = os.path.join(tmpdir, "omc_segt_%d_%d.wav" % (os.getpid(), i))
            q = os.path.join(tmpdir, "omc_segp_%d_%d.wav" % (os.getpid(), i))

            r = max(-10.0, min(10.0, float(rate) + random.uniform(-0.6, 0.6)))
            _synth(s, r, voice, volume, p)
            if os.path.isfile(p) and os.path.getsize(p) > 2000:
                _trim_silence(p, t)
                src = t if os.path.isfile(t) else p

                _pitch_shift(src, q, _sentence_k(s, base_k, i), norm=False)
                files.append(q if os.path.isfile(q) else src)
                gaps.append(_gap_of(s))
            for x in (p, t):
                try:
                    os.remove(x)
                except Exception:
                    pass
            else:
                try:
                    os.remove(p)
                except Exception:
                    pass
        if len(files) < 2:
            return False
        if not _join_wavs(files, gaps, out):
            return False
        _normalize(out, 0.90, 30)
        return os.path.getsize(out) > 2000
    finally:
        for p in files:
            try:
                os.remove(p)
            except Exception:
                pass


def _read_wav(path):
    with wave.open(path, "rb") as w:
        nch = w.getnchannels()
        sw = w.getsampwidth()
        fr = w.getframerate()
        n = w.getnframes()
        raw = w.readframes(n)
    if sw != 2:
        return None
    samples = list(struct.unpack("<%dh" % (len(raw) // 2), raw))
    return nch, fr, samples


def _lowpass(samples, nch, k=0.32, passes=1):
    out = list(samples)
    n = len(samples) // max(1, nch)
    for _ in range(max(1, int(passes))):
        prev = [0] * nch
        for i in range(n):
            base = i * nch
            for c in range(nch):
                v = out[base + c]
                prev[c] = int(prev[c] + k * (v - prev[c]))
                out[base + c] = prev[c]
    return out


def _pitch_shift(src, dst, k, norm=True):
    if abs(k - 1.0) < 0.02:
        try:
            shutil.copyfile(src, dst)
        except Exception:
            pass
        return dst
    try:
        got = _read_wav(src)
        if got is None:
            shutil.copyfile(src, dst)
            return dst
        nch, fr, samples = got
        total = len(samples) // max(1, nch)
        new_total = max(1, int(total / k))
        out = [0] * (new_total * nch)
        last = total - 1
        for i in range(new_total):
            pos = i * k
            i0 = int(pos)
            t = pos - i0
            base0 = (i0 - 1 if i0 > 0 else 0) * nch
            base1 = i0 * nch
            base2 = (i0 + 1 if i0 < last else last) * nch
            base3 = (i0 + 2 if i0 + 2 <= last else last) * nch
            t2 = t * t
            t3 = t2 * t
            for c in range(nch):
                s0 = samples[base0 + c]
                s1 = samples[base1 + c]
                s2 = samples[base2 + c]
                s3 = samples[base3 + c]
                v = 0.5 * ((2 * s1) + (-s0 + s2) * t
                           + (2 * s0 - 5 * s1 + 4 * s2 - s3) * t2
                           + (-s0 + 3 * s1 - 3 * s2 + s3) * t3)
                if v > 32767:
                    v = 32767
                elif v < -32768:
                    v = -32768
                out[i * nch + c] = int(v)


        if k > 1.10:
            out = _lowpass(out, nch, 0.56 if k > 1.20 else 0.70, 1)
        if norm:

            peak = max((abs(v) for v in out), default=0)
            if peak > 0:
                gain = min(4.0, (0.90 * 32767) / float(peak))
                out = [int(v * gain) for v in out]

            fade = min(len(out) // 2, int(fr * 0.03) * nch)
            for i in range(fade):
                g = i / float(fade)
                out[i] = int(out[i] * g)
                out[-1 - i] = int(out[-1 - i] * g)
        with wave.open(dst, "wb") as nw:
            nw.setnchannels(nch)
            nw.setsampwidth(2)
            nw.setframerate(fr)
            nw.writeframes(struct.pack("<%dh" % len(out), *out))
    except Exception:
        try:
            shutil.copyfile(src, dst)
        except Exception:
            pass
    return dst


def say_block(text, style="xiaokuang", volume=100, mood=0):
    text = (text or "").strip()
    if not text or not available() or style == "guan":
        return False
    if not _LOCK.acquire(blocking=False):
        return False
    try:
        return _say(text, style, volume, mood)
    finally:
        _LOCK.release()


def stop():
    try:
        import winsound
        winsound.PlaySound(None, winsound.SND_PURGE)
    except Exception:
        pass


def _render_to(text, style="xiaokuang", volume=100, path="", mood=0):
    text = _clean(text)
    if not text:
        return False



    if backend() in ("auto", "edge"):
        try:
            from . import tts_edge
            if tts_edge.available() and tts_edge.render_wav(
                    text, style, volume, path, mood):
                return True
            if backend() == "edge":
                return False
        except Exception:
            pass

    sid, _label, lang, rate_pct, k, _note = style_of(style)
    tone = detect_tone(text)

    if tone["tag"] == "plain":
        if mood > 0:
            tone = {"tag": "mood+", "rate": 0, "k": 1.03, "vol": 1.01}
        elif mood < 0:
            tone = {"tag": "mood-", "rate": 0, "k": 0.98, "vol": 0.96}
    pct = int(tone["rate"]) + (22 if sid == "xiaokuang" else 0)
    vol = max(0, min(100, int(volume * tone["vol"])))
    k *= tone["k"]
    try:



        if _winrt_ok():
            v = _oc_voice(lang)
            if v:
                raw = path + ".tone.wav"
                if _synth_winrt(text, v, pct, vol, raw):
                    if abs(k - 1.0) >= 0.02:
                        _pitch_shift(raw, path, k)
                    else:
                        shutil.copyfile(raw, path)
                    try:
                        os.remove(raw)
                    except Exception:
                        pass
                    _normalize(path, 0.90, 30)
                    return True
        d = tempfile.gettempdir()
        voice = _voice_for(lang)

        comp = 0
        if k > 1.05:
            comp = int(round((k - 1.0) * 5))
        elif k < 0.95:
            comp = -int(round((1.0 - k) * 5))
        extra = 2 if sid == "xiaokuang" else 0
        rate = max(-10, min(10, int(rate_pct) + comp + int(tone["rate"]) // 10 + extra))


        segs = _sentences(text)
        if len(segs) > 1:

            if _synth_joined(segs, rate, voice, volume, path, d, base_k=k):
                return True
        p = path + ".raw.wav"
        _synth(text, rate, voice, volume, p)
        if os.path.isfile(p) and os.path.getsize(p) < 2000 and voice:

            _synth(text, rate, _voice_for("zh"), volume, p)
        if not os.path.isfile(p) or os.path.getsize(p) < 2000:
            return False
        _pitch_shift(p, path, k)
        try:
            os.remove(p)
        except Exception:
            pass
        return os.path.getsize(path) > 2000
    except Exception:
        return False


def _voice_cache_path():
    return os.path.join(os.path.expanduser("~"), ".simple_mc_launcher",
                        "tts_voices.json")


def _voice_cache_read():
    try:
        with open(_voice_cache_path(), "r", encoding="utf-8") as f:
            d = json.load(f)
        rows = [(str(r[0]), str(r[1]), str(r[2])) for r in d.get("voices") or []]
        if rows:
            _OC["voices"], _OC["ok"], _OC["tried"] = rows, True, True
            return rows
    except Exception:
        pass
    return []


def _voice_cache_write():
    try:
        p = _voice_cache_path()
        os.makedirs(os.path.dirname(p), exist_ok=True)
        tmp = p + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"voices": [list(r) for r in _OC["voices"]]}, f,
                      ensure_ascii=False)
        os.replace(tmp, p)
    except Exception:
        pass


def _oc_list():
    if _OC["tried"]:
        return _OC["voices"]
    if _OC["n"] >= 3:
        return []
    if _OC["n"] == 0 and _voice_cache_read():
        return _OC["voices"]
    _OC["n"] += 1
    path = ""
    try:
        fd, path = tempfile.mkstemp(suffix=".ps1", prefix="omc_oc_")
        os.close(fd)
        with open(path, "w", encoding="utf-8-sig") as f:
            f.write(_OC_PROBE)
        out = subprocess.run([_ps_winrt(), "-NoProfile", "-ExecutionPolicy",
                              "Bypass", "-File", path], capture_output=True,
                             timeout=60, creationflags=_flags()
                             ).stdout.decode("utf-8", "replace")
        rows = []
        for ln in out.splitlines():
            bits = ln.strip().split("|")
            if len(bits) >= 3 and bits[0]:
                rows.append((bits[0].strip(), bits[1].strip(), bits[2].strip()))
        _OC["voices"] = rows
        _OC["ok"] = bool(rows)
        _OC["tried"] = bool(rows)
        if rows:
            _voice_cache_write()
    except Exception:
        _OC["voices"], _OC["ok"], _OC["tried"] = [], False, False
    finally:
        try:
            if path:
                os.remove(path)
        except Exception:
            pass
    return _OC["voices"]


def _winrt_ok():
    _oc_list()
    return bool(_OC["ok"])


def _oc_voice(lang="zh"):
    want = "en" if lang == "en" else "zh"
    pool = [r for r in _oc_list() if r[0].lower().startswith(want)]
    if not pool:
        return ""
    for r in pool:
        if any(n in r[1].lower() for n in _NN_NAMES):
            return r[1]
    for p in _PREF_NAMES:
        for r in pool:
            if p in r[1].lower():
                return r[1]
    return pool[0][1]


def voice_name(lang="zh"):
    if _winrt_ok():
        return _oc_voice(lang) or _voice_for(lang)
    return _voice_for(lang)


def _ssml_winrt(text, rate_pct, volume):
    marks = _BREAK_MS
    body, buf = "", ""
    for ch in text:
        if ch in "\r":
            continue
        buf += ch
        if ch in marks:
            body += _xml_escape(buf)
            body += '<break time="%dms"/>' % int(marks[ch])
            buf = ""
        elif ch == "\n":
            body += _xml_escape(buf[:-1])
            body += '<break time="%dms"/>' % int(marks["\n"])
            buf = ""
    body += _xml_escape(buf)
    return ('<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" '
            'xml:lang="zh-CN"><prosody rate="%+d%%" volume="%d">%s</prosody></speak>'
            % (max(-40, min(40, int(rate_pct))), max(0, min(100, int(volume))), body))


def _synth_winrt(text, voice, rate_pct, volume, path):
    try:
        ssml = _ssml_winrt((text or "")[:600], rate_pct, volume)
        if _DAEMON.say(ssml, voice, os.path.abspath(path)):
            return True
        code = (_OC_SYNTH.replace("__VOICE__", voice.replace("'", "''"))
                .replace("__SSML__", ssml)
                .replace("__OUT__", os.path.abspath(path).replace("\\", "\\\\")))
        fd, sp = tempfile.mkstemp(suffix=".ps1", prefix="omc_oc_s_")
        os.close(fd)
        try:
            with open(sp, "w", encoding="utf-8-sig") as f:
                f.write(code)
            subprocess.run([_ps_winrt(), "-NoProfile", "-ExecutionPolicy", "Bypass",
                            "-File", sp], capture_output=True, timeout=90,
                           creationflags=_flags())
        finally:
            try:
                os.remove(sp)
            except Exception:
                pass
        return os.path.isfile(path) and os.path.getsize(path) > 2000
    except Exception:
        return False


def _say(text, style="xiaokuang", volume=100, mood=0):
    tmp = ""
    try:
        tmp = os.path.join(tempfile.gettempdir(), "omc_tts_%d.wav" % int(os.getpid()))
        if not _render_to(text, style, volume, tmp, mood):
            return False
        import winsound
        winsound.PlaySound(tmp, winsound.SND_FILENAME)
        return True
    except Exception:
        return False
    finally:
        if tmp:
            try:
                os.remove(tmp)
            except Exception:
                pass


def _speak_stream(text, style, volume, mood):
    import winsound
    segs = _sentences(_clean(text), limit=6) or [text]
    tmp = tempfile.gettempdir()
    pid = int(os.getpid())

    def prep(i):
        if i >= len(segs):
            return ""
        p = os.path.join(tmp, "omc_say_%d_%d.wav" % (pid, i))
        try:
            if _render_to(segs[i], style, volume, p, mood):
                return p
        except Exception:
            pass
        return ""

    cur = prep(0)
    i = 0
    while cur:
        box = {}
        th = None
        if i + 1 < len(segs):
            th = threading.Thread(target=lambda j=i + 1: box.update(p=prep(j)),
                                  daemon=True)
            th.start()
        try:
            winsound.PlaySound(cur, winsound.SND_FILENAME)
        except Exception:
            pass
        try:
            os.remove(cur)
        except Exception:
            pass
        cur = ""
        if th is not None:
            th.join(timeout=12)
            cur = box.get("p") or ""
        i += 1


def speak(text, style="xiaokuang", volume=100, mood=0):
    text = (text or "").strip()
    if not text or not available() or style == "guan":
        return False

    def work():
        if not _LOCK.acquire(blocking=False):
            return
        try:
            _speak_stream(text, style, volume, mood)
        finally:
            _LOCK.release()

    threading.Thread(target=work, daemon=True).start()
    return True


def render(text, style="xiaokuang", volume=100, path="", mood=0):
    if not text or not available() or not path:
        return ""
    return path if _render_to(text, style, volume, path, mood) else ""


def preview(style, text="我是小矿，这个声音听得清吗？"):
    return speak(text, style, 95)
