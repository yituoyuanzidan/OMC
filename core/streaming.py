
import os
import socket
import subprocess

EXE_HINTS = (
    os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"),
                 "Sunshine", "sunshine.exe"),
    os.path.join(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"),
                 "Sunshine", "sunshine.exe"),
    os.path.join(os.environ.get("LOCALAPPDATA", ""), "Sunshine", "sunshine.exe"),
)
WEB_PORT = 47990
GAME_PORT = 47989
PAIR_PORT = 47984


def _port_open(port, timeout=0.35):
    s = socket.socket()
    s.settimeout(timeout)
    try:
        s.connect(("127.0.0.1", port))
        return True
    except Exception:
        return False
    finally:
        try:
            s.close()
        except Exception:
            pass


def find_exe():
    for p in EXE_HINTS:
        try:
            if p and os.path.isfile(p):
                return p
        except Exception:
            pass

    try:
        for d in (os.environ.get("PATH") or "").split(os.pathsep):
            p = os.path.join(d, "sunshine.exe")
            if os.path.isfile(p):
                return p
    except Exception:
        pass
    return ""


def is_running():
    if _port_open(GAME_PORT) or _port_open(PAIR_PORT) or _port_open(WEB_PORT):
        return True
    try:
        out = subprocess.run(
            ["tasklist", "/FI", "IMAGENAME eq sunshine.exe", "/NH"],
            capture_output=True, timeout=6,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        txt = (out.stdout or b"").decode("mbcs", "replace").lower()
        return "sunshine.exe" in txt
    except Exception:
        return False


def detect(lan_ip=""):
    exe = find_exe()
    running = is_running() if exe else _port_open(GAME_PORT)
    ip = lan_ip or ""
    web = ""
    if ip:
        web = "https://%s:%d" % (ip, WEB_PORT)
    if running and ip:
        msg = "串流服务在跑。手机装 Moonlight，搜到这台电脑就能连上玩。"
    elif exe:
        msg = "电脑上装了 Sunshine，但没在运行。启动它以后手机用 Moonlight 连。"
    else:
        msg = "电脑上还没装串流服务。想用手机玩就得装 Sunshine（免费开源）。"
    return {"installed": bool(exe), "running": bool(running),
            "exe": exe, "web": web, "ip": ip,
            "game_port": GAME_PORT, "web_port": WEB_PORT,
            "msg": msg}
