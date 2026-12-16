
import argparse
import os
import sys

DUMP_DIR = r"D:\logs\bridge"


def list_caps():
    if not os.path.isdir(DUMP_DIR):
        print("还没有抓包目录：%s" % DUMP_DIR)
        return []
    rows = []
    for fn in sorted(os.listdir(DUMP_DIR)):
        p = os.path.join(DUMP_DIR, fn)
        if os.path.isfile(p):
            rows.append((fn, os.path.getsize(p)))
    for fn, size in rows:
        print("  %-28s %6d 字节" % (fn, size))
    return rows


def hexdiff(a_path, b_path, limit=256):
    a = open(a_path, "rb").read(limit)
    b = open(b_path, "rb").read(limit)
    print("%-6s %-24s | %-24s" % ("偏移", os.path.basename(a_path)[:24],
                                  os.path.basename(b_path)[:24]))
    print("-" * 64)
    same = 0
    for i in range(max(len(a), len(b))):
        ha = "%02x" % a[i] if i < len(a) else "--"
        hb = "%02x" % b[i] if i < len(b) else "--"
        mark = "  " if ha == hb else ">>"
        if ha == hb:
            same += 1
        print("%04x   %-2s %-2s %s" % (i, ha, hb, mark))
    print("-" * 64)
    print("相同字节 %d / 对照长度 %d" % (same, max(len(a), len(b))))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("a", nargs="?")
    ap.add_argument("b", nargs="?")
    a = ap.parse_args()
    if not a.a or not a.b:
        list_caps()
        print("\n用法：python tools\\bridge_compare.py 文件A 文件B")
        return 0
    pa = a.a if os.path.isabs(a.a) else os.path.join(DUMP_DIR, a.a)
    pb = a.b if os.path.isabs(a.b) else os.path.join(DUMP_DIR, a.b)
    hexdiff(pa, pb)
    return 0


if __name__ == "__main__":
    sys.exit(main())
