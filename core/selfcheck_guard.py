
from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from guard_session import (GuardedSession, recover_if_needed, guard_base,
                           SESSION_LOG_FILES)

REAL = r"C:\Users\Lenovo\Desktop\.minecraft\versions\1.21.11布吉岛"


def sha(p: str) -> str:
    return hashlib.sha256(open(p, "rb").read()).hexdigest()[:16]


def build_fixture(root: str) -> None:
    os.makedirs(os.path.join(root, "mods"), exist_ok=True)
    os.makedirs(os.path.join(root, "logs"), exist_ok=True)
    os.makedirs(os.path.join(root, "crash-reports"), exist_ok=True)

    src_opt = os.path.join(REAL, "options.txt")
    if os.path.isfile(src_opt):
        shutil.copy2(src_opt, os.path.join(root, "options.txt"))
    else:
        open(os.path.join(root, "options.txt"), "w", encoding="utf-8").write(
            "mouseSensitivity:0.500\nfov:70\nguiScale:0\nautoJump:false\n")

    json.dump([{"name": "old1", "uuid": "a"}, {"name": "old2", "uuid": "b"}],
              open(os.path.join(root, "usercache.json"), "w", encoding="utf-8"))

    open(os.path.join(root, "servers.dat"), "wb").write(b"NBT-SERVER-LIST")
    json.dump({"clientToken": "SECRET", "accounts": {"a": {"accessToken": "T", "remoteId": "R"}}},
              open(os.path.join(root, "launcher_accounts.json"), "w", encoding="utf-8"))
    open(os.path.join(root, "launcher_profiles.json"), "w", encoding="utf-8").write(
        json.dumps({"clientToken": "SECRET-TOKEN", "profiles": {}}))

    for fn in ("voicechat-neoforge-1.21.11-2.6.24.jar", "IMBlocker-6.2.2.jar"):
        open(os.path.join(root, "mods", fn), "wb").write(b"PK\x03\x04fake")


    open(os.path.join(root, "logs", "latest.log"), "w", encoding="utf-8").write(
        "C:\\Users\\someone\\runtime\nhostname=SECRET-PC\n")
    open(os.path.join(root, "logs", "simplemc-1.21.11.log"), "w", encoding="utf-8").write("old launcher log\n")
    open(os.path.join(root, "logs", "2025-01-01-1.log.gz"), "wb").write(b"gz")
    open(os.path.join(root, "crash-reports", "crash-1.txt"), "w", encoding="utf-8").write("x")
    open(os.path.join(root, "hs_err_pid1234.log"), "w", encoding="utf-8").write("JVM args")
    open(os.path.join(root, "replay_pid1234.log"), "w", encoding="utf-8").write("replay")


def main():
    tmp = tempfile.mkdtemp(prefix="omc_guard_test_")
    gd = os.path.join(tmp, "game")
    os.makedirs(gd)
    build_fixture(gd)

    before = {n: sha(os.path.join(gd, n)) for n in
              ("options.txt", "usercache.json", "launcher_profiles.json",
               "launcher_accounts.json", "servers.dat")}
    before_mods = sorted(os.listdir(os.path.join(gd, "mods")))
    before_opt_text = open(os.path.join(gd, "options.txt"), encoding="utf-8").read()

    def _sens(t):
        for ln in t.splitlines():
            if ln.startswith("mouseSensitivity:"):
                return ln.split(":", 1)[1]
        return None

    ok = True
    sess = GuardedSession(gd, "TestPlayer", enabled=True, proxy="127.0.0.1:1081")
    with sess:
        acc = sess.patched_account({"name": "TestPlayer", "uuid": "fixed-uuid"})
        jvm = sess.extra_jvm()
        base = guard_base(gd)

        opt = open(os.path.join(gd, "options.txt"), encoding="utf-8").read()
        uc = open(os.path.join(gd, "usercache.json"), encoding="utf-8").read()
        mods = sorted(os.listdir(os.path.join(gd, "mods")))


        slog = sess.session_log_path("simplemc-1.21.11.log")
        open(slog, "w", encoding="utf-8").write("session output\n")

        checks = [
            ("options 已随机化", _sens(opt) != _sens(before_opt_text)
             and _sens(opt) is not None),
            ("usercache 已清空", uc.strip() == "[]"),
            ("语音 mod 已移走", not any("voicechat" in m for m in mods)),
            ("其他 mod 保留", any("IMBlocker" in m for m in mods)),
            ("会话目录在临时目录", not sess.dir.startswith(gd) and os.path.isdir(sess.dir)),
            ("游戏目录无 .omc_guard", not os.path.exists(os.path.join(gd, ".omc_guard"))),
            ("静默日志写入会话目录", os.path.isfile(os.path.join(sess.dir, "log4j2-silent.xml"))),
            ("pending 在临时根目录", os.path.isfile(os.path.join(base, "pending.json"))),
            ("活动锁存在", os.path.isfile(os.path.join(base, "active.lock"))),
            ("UUID 已随机", acc["uuid"] != "fixed-uuid" and acc["uuid"].count("-") == 4),
            ("JVM 含 preferIPv4Stack", "preferIPv4Stack=true" in jvm),
            ("JVM 含 socks 代理", "socksProxyHost=127.0.0.1" in jvm and "socksProxyPort=1081" in jvm),
            ("JVM 含静默日志配置", "log4j2.configurationFile" in jvm),
            ("JVM tmpdir 在会话目录", sess.dir in jvm and " " not in sess.dir),
            ("JVM 无 user.home 泄漏", "user.home" not in jvm),
            ("servers.dat 已清空", os.path.getsize(os.path.join(gd, "servers.dat")) == 0),
            ("账户令牌已清洗",
             "SECRET" not in open(os.path.join(gd, "launcher_accounts.json"),
                                  encoding="utf-8").read()),
            ("旧 MC 日志已清", not os.path.isfile(os.path.join(gd, "logs", "latest.log"))),
            ("旧启动器日志已清", not os.path.isfile(os.path.join(gd, "logs", "simplemc-1.21.11.log"))),
            ("旧崩溃报告已清", not os.path.isdir(os.path.join(gd, "crash-reports"))),
            ("hs_err/replay 已清", not os.path.isfile(os.path.join(gd, "hs_err_pid1234.log"))
             and not os.path.isfile(os.path.join(gd, "replay_pid1234.log"))),
            ("会话日志不在游戏目录", os.path.isfile(slog) and not slog.startswith(gd)),
        ]


        try:
            GuardedSession(gd, "Second", enabled=True).__enter__()
            checks.append(("并发会话被拒绝", False))
        except RuntimeError:
            checks.append(("并发会话被拒绝", True))


        rec_active = recover_if_needed(gd)
        checks.append(("活动会话不被 recover 干扰",
                       rec_active.get("active") is True
                       and sha(os.path.join(gd, "options.txt")) != before["options.txt"]))

        print("=== 施加中 ===")
        for name, cond in checks:
            print(f"  {'OK ' if cond else 'FAIL'} {name}")
            ok &= cond
        session_dir = sess.dir
        session_log = slog


    after = {n: sha(os.path.join(gd, n)) for n in before}
    mods_after = sorted(os.listdir(os.path.join(gd, "mods")))
    post = [
        ("原文件逐字节还原", before == after),
        ("MC 日志已删除", not os.path.isfile(os.path.join(gd, "logs", "latest.log"))),
        ("旧启动器日志已删除", not os.path.isfile(os.path.join(gd, "logs", "simplemc-1.21.11.log"))),
        ("崩溃报告已删除", not os.path.isdir(os.path.join(gd, "crash-reports"))),
        ("mod 集合还原", before_mods == mods_after),
        ("pending 已清除", not os.path.isfile(os.path.join(base, "pending.json"))),
        ("锁已释放", not os.path.isfile(os.path.join(base, "active.lock"))),
        ("游戏目录无 .omc_guard", not os.path.exists(os.path.join(gd, ".omc_guard"))),
        ("无 sessions.jsonl 记录", not any(
            "sessions.jsonl" in fs for _, _, fs in os.walk(gd))),
        ("备份/令牌已删", not os.path.isdir(os.path.join(session_dir, "backup"))),
        ("静默配置已删", not os.path.isfile(os.path.join(session_dir, "log4j2-silent.xml"))),
        ("会话日志暂留供界面读取", os.path.isfile(session_log)),
    ]
    print("\n=== 退出后 ===")
    for k, v in after.items():
        print(f"  {k:<24} {v}  {'(同前)' if before[k] == v else '(已变!)'}")
    print("  mods:", mods_after)
    for name, cond in post:
        print(f"  {'OK ' if cond else 'FAIL'} {name}")
        ok &= cond


    try:
        sess._restore()
        idem = True
    except Exception:
        idem = False
    idem &= ({n: sha(os.path.join(gd, n)) for n in before} == before)
    print(f"  {'OK ' if idem else 'FAIL'} _restore 幂等")
    ok &= idem


    gd2 = os.path.join(tmp, "game2")
    os.makedirs(gd2)
    build_fixture(gd2)
    gd2_before_opt = sha(os.path.join(gd2, "options.txt"))
    sess2 = GuardedSession(gd2, "CrashTest", enabled=True).__enter__()
    sdir2 = sess2.dir

    lock = os.path.join(guard_base(gd2), "active.lock")
    lk = json.load(open(lock, encoding="utf-8"))
    lk["pid"] = 999999
    json.dump(lk, open(lock, "w", encoding="utf-8"))
    open(os.path.join(gd2, "hs_err_pid999.log"), "w", encoding="utf-8").write("x")
    rec = recover_if_needed(gd2)
    restored_opt = open(os.path.join(gd2, "options.txt"), encoding="utf-8").read()
    mods2 = sorted(os.listdir(os.path.join(gd2, "mods")))
    crash_ok = (rec.get("recovered")
                and sha(os.path.join(gd2, "options.txt")) == gd2_before_opt
                and before_mods == mods2
                and not os.path.isdir(sdir2)
                and not os.path.exists(os.path.join(gd2, "hs_err_pid999.log"))
                and not os.path.isfile(lock)
                and not os.path.isfile(os.path.join(guard_base(gd2), "pending.json")))
    print("\n=== 崩溃恢复 ===")
    print(f"  {'OK ' if crash_ok else 'FAIL'} recover -> {rec}")
    ok &= crash_ok


    gd3 = os.path.join(tmp, "game3")
    os.makedirs(gd3)
    build_fixture(gd3)
    leg = os.path.join(gd3, ".omc_guard")
    os.makedirs(os.path.join(leg, "backup"))
    open(os.path.join(leg, "backup", "options.txt"), "w", encoding="utf-8").write(
        "mouseSensitivity:0.111\nORIGINAL\n")
    open(os.path.join(leg, "sessions.jsonl"), "w", encoding="utf-8").write("{}\n")
    json.dump({"state": "active", "backup": {
        "options.txt": os.path.join(leg, "backup", "options.txt")}},
              open(os.path.join(leg, "pending.json"), "w", encoding="utf-8"))
    rec3 = recover_if_needed(gd3)
    o3 = open(os.path.join(gd3, "options.txt"), encoding="utf-8").read()
    leg_ok = rec3.get("recovered") and "ORIGINAL" in o3 and not os.path.exists(leg)
    print(f"  {'OK ' if leg_ok else 'FAIL'} 旧版 .omc_guard 恢复并删除")
    ok &= leg_ok


    import subprocess
    gd4 = os.path.join(tmp, "game4")
    os.makedirs(gd4)
    build_fixture(gd4)
    h_before = sha(os.path.join(gd4, "options.txt"))
    s4 = GuardedSession(gd4, "WatcherTest", enabled=True)
    s4.__enter__()
    changed = sha(os.path.join(gd4, "options.txt")) != h_before
    proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(1.2)"])
    s4.attach(proc)
    t0 = time.perf_counter()
    s4.__exit__(None, None, None)
    exit_ms = (time.perf_counter() - t0) * 1000
    time.sleep(2.0)
    h_after = sha(os.path.join(gd4, "options.txt"))
    print("\n=== 非阻塞还原 ===")
    w_ok = (exit_ms < 300) and changed and h_after == h_before
    print(f"  {'OK ' if exit_ms < 300 else 'FAIL'} __exit__ 立即返回 {exit_ms:.0f} ms")
    print(f"  {'OK ' if changed else 'FAIL'} 施加已生效（文件确实变了）")
    print(f"  {'OK ' if h_after == h_before else 'FAIL'} 进程退出后已还原 {h_after}")
    ok &= w_ok

    time.sleep(0.3)
    shutil.rmtree(tmp, ignore_errors=True)
    print("\n结果:", "全部通过" if ok else "存在失败项")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
