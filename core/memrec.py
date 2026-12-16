
import os


def total_ram_mb():

    try:
        import ctypes

        class MEMORYSTATUSEX(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong),
                        ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong),
                        ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong),
                        ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong),
                        ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]

        stat = MEMORYSTATUSEX()
        stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
            return int(stat.ullTotalPhys / 1048576)
    except Exception:
        pass

    try:
        with open("/proc/meminfo", "r") as f:
            for line in f:
                if line.startswith("MemTotal:"):
                    return int(line.split()[1]) // 1024
    except Exception:
        pass

    try:
        import subprocess
        out = subprocess.check_output(["sysctl", "-n", "hw.memsize"],
                                      stderr=subprocess.DEVNULL)
        return int(out.strip()) // 1048576
    except Exception:
        pass
    return 0


def avail_ram_mb():
    try:
        import ctypes

        class MEMORYSTATUSEX(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong),
                        ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong),
                        ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong),
                        ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong),
                        ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]

        stat = MEMORYSTATUSEX()
        stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
            return int(stat.ullAvailPhys / 1048576)
    except Exception:
        pass
    try:
        with open("/proc/meminfo", "r") as f:
            for line in f:
                if line.startswith("MemAvailable:"):
                    return int(line.split()[1]) // 1024
    except Exception:
        pass
    return 0


def mod_count(game_dir):
    d = os.path.join(game_dir, "mods")
    if not os.path.isdir(d):
        return 0
    return len([f for f in os.listdir(d) if f.lower().endswith(".jar")])


def recommend(game_dir, mc_version=""):
    total = total_ram_mb()
    mods = mod_count(game_dir)
    major = 0
    try:
        parts = (mc_version or "").split(".")
        if parts and parts[0].isdigit():
            major = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 0
    except Exception:
        major = 0

    if total and total < 7000:
        base = 2048
    elif total and total < 12000:
        base = 4096
    else:
        base = 4096

    if mods >= 80:
        base = max(base, 8192)
    elif mods >= 40:
        base = max(base, 6144)
    elif mods >= 15:
        base = max(base, 5120)


    if major >= 18 and base < 6144:
        base = 6144

    if total:
        cap = int(total * 0.6)
        base = min(base, cap)


    avail = avail_ram_mb()
    if avail:
        base = min(base, int(avail * 0.75))
    base = min(base, 12288)
    base = max(1024, base - (base % 512))

    total_txt = ("%.1f GB" % (total / 1024.0)) if total else "未知"
    reason = ("物理内存 %s，已装模组 %d 个，版本 %s -> 建议 %d MB"
              % (total_txt, mods, mc_version or "未知", base))
    if avail:
        reason += "（当前可用 %.1f GB）" % (avail / 1024.0)
    if total and total < 7000:
        reason += "（内存偏小，模组别开太多）"
    return base, reason
