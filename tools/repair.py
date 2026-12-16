
import argparse
import os
import sys

SRC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, SRC)

from core import config, http, integrity


def sha1_of(path):
    return integrity._sha1(path)


def download_one(path, sha, url, mirror="official", retries=3):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".part"
    for i in range(retries):
        try:
            http.download_file(url, tmp, mirror, retries=1)
            if sha and sha1_of(tmp) != sha:
                print("   校验不符，重试 %d/%d" % (i + 1, retries))
                continue
            os.replace(tmp, path)
            return True
        except Exception as e:
            print("   下载失败（%s），重试 %d/%d" % (e, i + 1, retries))
    try:
        if os.path.exists(tmp):
            os.remove(tmp)
    except Exception:
        pass
    return False



def auto_fix(gd, vid, mirror="official", deep=False, assume_yes=False):
    import shutil

    vjson = os.path.join(gd, "versions", vid, vid + ".json")
    if not os.path.isfile(vjson):
        print("这个版本连 %s.json 都没有（下载中断或目录被删），没法补齐" % vid)
        print("建议直接删掉重装。")
        if not assume_yes:
            try:
                ans = input("现在删除这个版本目录？[y/N] ").strip().lower()
            except Exception:
                ans = ""
            if ans not in ("y", "yes"):
                return 3
        import shutil as _sh
        vdir0 = os.path.join(gd, "versions", vid)
        if os.path.isdir(vdir0):
            _sh.rmtree(vdir0, ignore_errors=True)
            print("已删除：%s" % vdir0)
        return 4

    chk = integrity.check(gd, vid, deep=deep)
    print("第一次体检：应有 %d | 缺 %d | 不符 %d"
          % (chk["total"], len(chk["missing"]), len(chk["mismatch"])))
    if chk["ok"]:
        print("完整，无需处理")
        return 0

    todo = integrity.files_to_fix(gd, vid, deep=deep)
    print("需要补齐 %d 个文件" % len(todo))
    ok = fail = 0
    for i, (path, sha, url) in enumerate(todo, 1):
        print("[%d/%d] %s" % (i, len(todo), os.path.relpath(path, gd)))
        if download_one(path, sha, url, mirror):
            ok += 1
        else:
            fail += 1

    chk2 = integrity.check(gd, vid, deep=False)
    print("补齐后复查：缺 %d | 不符 %d（修复 %d，失败 %d）"
          % (len(chk2["missing"]), len(chk2["mismatch"]), ok, fail))
    if chk2["ok"]:
        print("已修好，可以启动游戏")
        return 0

    vdir = os.path.join(gd, "versions", vid)
    print("\n还是不完整：%s" % vdir)
    print("留着它启动必定失败，建议删掉重装。")
    if not assume_yes:
        try:
            ans = input("现在删除这个版本目录？[y/N] ").strip().lower()
        except Exception:
            ans = ""
        if ans not in ("y", "yes"):
            print("保留未删，请手动处理")
            return 3

    if os.path.isdir(vdir) and os.path.normpath(os.path.dirname(vdir)) == \
            os.path.normpath(os.path.join(gd, "versions")):
        shutil.rmtree(vdir, ignore_errors=True)
        print("已删除：%s（去下载版本页重装这个版本）" % vdir)
    return 4


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("version")
    ap.add_argument("--fix", action="store_true", help="真正下载修复")
    ap.add_argument("--deep", action="store_true", help="连 assets 也逐个校验 sha1（慢）")
    ap.add_argument("--mirror", default="official", choices=("official", "bmcl"))
    ap.add_argument("--game-dir", default="")
    ap.add_argument("--auto", action="store_true",
                    help="一条龙：体检 → 补齐 → 复查 → 还是坏就删掉这个版本")
    ap.add_argument("--yes", action="store_true", help="删版本时不再询问")
    a = ap.parse_args()

    gd = a.game_dir or config.Config().get("game_dir")
    print("游戏目录：%s" % gd)
    if a.auto:
        return auto_fix(gd, a.version, a.mirror, a.deep, a.yes)
    chk = integrity.check(gd, a.version, deep=a.deep)
    print("应有 %d 个文件 | 缺 %d | 校验不符 %d"
          % (chk["total"], len(chk["missing"]), len(chk["mismatch"])))
    if chk["ok"]:
        print("完整，不需要修复")
        return 0

    todo = integrity.files_to_fix(gd, a.version, deep=a.deep)
    print("可修复 %d 个（其余缺地址的需重新安装该版本）" % len(todo))
    if not a.fix:
        for p, _s, u in todo[:10]:
            print("  ", os.path.relpath(p, gd), "<-", u[:80])
        print("\n加 --fix 执行下载修复")
        return 0

    ok = fail = 0
    for i, (path, sha, url) in enumerate(todo, 1):
        print("[%d/%d] %s" % (i, len(todo), os.path.relpath(path, gd)))
        if download_one(path, sha, url, a.mirror):
            ok += 1
        else:
            fail += 1
    print("\n完成：修复 %d，失败 %d" % (ok, fail))
    return 0 if fail == 0 else 3


if __name__ == "__main__":
    sys.exit(main())
