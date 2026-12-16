
import argparse
import json
import os
import sys

SRC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, SRC)

from core import fulcrum_bridge as fb


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--email", default="")
    ap.add_argument("--code", default="", help="163 邮箱的客户端授权码")
    ap.add_argument("--phone", default="")
    ap.add_argument("--sms", default="", help="短信验证码（拿到后填这里）")
    ap.add_argument("--role", default="", help="布吉岛角色名")
    ap.add_argument("--no-start", action="store_true", help="不要自动拉起 Fulcrum")
    ap.add_argument("--random", action="store_true", help="用一个随机账号登录（可能需手动拖滑块）")
    a = ap.parse_args()

    if a.status:
        print(json.dumps(fb.status(), ensure_ascii=False, indent=2))
        return 0

    log = []
    if not fb.running():
        if a.no_start:
            print("Fulcrum 没在运行（--no-start 已指定，不再自动拉起）")
            return 2
        r = fb.start_fulcrum()
        log.append(r["note"])
        if not r["ok"]:
            print("\n".join(log))
            return 2

    if a.random:
        r = fb.random_login()
        log.append("随机账号：" + r["note"])
        if not r["ok"]:
            print("\n".join(log))
            return 4

    if a.email:
        r = fb.login("email", a.email, a.code)
        log.append("邮箱登录：" + r["note"])
        if not r["ok"]:
            log.append("提示：网易邮箱账号这里要填「客户端授权码」，不是网页密码；"
                       "手机号账号请改用 --phone 走短信")
    elif a.phone:
        r = fb.login("phone", a.phone, a.sms)
        log.append("手机号登录：" + r["note"])

    r = fb.start_proxy(role=a.role)
    log.append("代理：" + r["note"])
    ok = fb.port_open()

    print("\n".join(log))
    print("本地进服地址：", fb.LOCAL_SERVER, "（" + ("已监听" if ok else "未监听") + "）")
    print("\n启动游戏时把服务器填：%s" % fb.LOCAL_SERVER)
    print("或在 OMC 启动页「进游戏自动进入的服务器」里填 %s" % fb.LOCAL_SERVER)
    return 0 if ok else 3


if __name__ == "__main__":
    sys.exit(main())
