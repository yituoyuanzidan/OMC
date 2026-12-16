
import os
import sys
import threading
import time





from core import syscheck

if "--doctor" in sys.argv:

    print(syscheck.report_text())
    sys.exit(0)



if "--rng-crack" in sys.argv:
    from core.enchant_rng import cli_main
    sys.exit(cli_main(sys.argv))

_CAN_RUN = syscheck.preflight()
if not _CAN_RUN:
    sys.exit(2)

try:
    from PySide6.QtCore import QTimer
    from PySide6.QtGui import QColor, QFont, QIcon, QPixmap
    from PySide6.QtWidgets import QApplication

    from core import shortcut, i18n, platform_utils, qtzh
    from core.config import Config
    from ui import style
    from ui.main_window import MainWindow
    _QT_ERROR = ""
except Exception as _e:
    _QT_ERROR = "%s: %s" % (type(_e).__name__, _e)


def _resource(rel):
    if getattr(sys, "frozen", False):
        base = getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
    else:
        base = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base, rel)


def _warm_net():
    import threading

    def work():
        try:
            import encodings.idna
            import socket
            import ssl
            import urllib.request
            from core import http as omc_http
            omc_http.ssl_context()
        except Exception:
            pass

    threading.Thread(target=work, name="net-warm", daemon=True).start()


def main():
    if _QT_ERROR:

        syscheck.native_alert(
            "OMC 启动器：界面组件加载失败",
            "界面库（PySide6 / Qt）没能加载起来。\n\n"
            "错误信息：\n%s\n\n"
            "通常是这两种情况：\n"
            "1. 系统缺 Visual C++ 2015-2022 运行库 → 装一遍微软官方那个 x64 安装包，重启再开；\n"
            "2. 显卡驱动太旧 / 是虚拟机的软件显卡 → 更新显卡驱动，或在设置里关掉壁纸与预告片。\n\n"
            "自检报告已经写在：%s\n"
            % (_QT_ERROR, os.path.join(syscheck._log_dir(), "syscheck.log")))
        return 3




    _eq_logged = {"n": 0}

    def _log_event_error():
        if _eq_logged["n"] >= 200:
            return
        _eq_logged["n"] += 1
        try:
            import traceback

            p = os.path.join(os.path.expanduser("~/.simple_mc_launcher"),
                             "crash.log")
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "a", encoding="utf-8") as f:
                f.write("\n=== %s 界面回调异常（已兜住，未退出） ===\n"
                        % time.strftime("%Y-%m-%d %H:%M:%S"))
                traceback.print_exception(*sys.exc_info(), file=f)
        except Exception:
            pass

    class _SafeApp(QApplication):
        def notify(self, receiver, event):
            try:
                return super().notify(receiver, event)
            except Exception:
                _log_event_error()
                return False

    app = _SafeApp(sys.argv)



    try:
        from PySide6.QtGui import QPixmapCache

        QPixmapCache.setCacheLimit(64 * 1024)
    except Exception:
        pass


    try:
        from core import single

        _single_lock = single.acquire()
        if _single_lock is False:



            reason = getattr(single, "last_reason", "")
            if reason in ("no_window", "locked"):
                syscheck.native_alert(
                    "OMC 启动器：这次没能打开",
                    "已经有一个 OMC 进程占着启动锁，但它的窗口没能显示出来"
                    "（也可能是锁文件被安全软件锁住了）。\n\n"
                    "可以这样处理：\n"
                    "1. 按 Ctrl+Shift+Esc 打开任务管理器，结束所有 OMC.exe；\n"
                    "2. 到 %s 删掉 omc.launcher.lock，再重新打开启动器；\n"
                    "3. 如果反复出现，把杀毒软件里的 OMC 目录加进白名单。\n\n"
                    "锁文件路径：%s"
                    % (os.path.expanduser("~/.simple_mc_launcher"),
                       os.path.join(os.path.expanduser("~/.simple_mc_launcher"),
                                    "omc.launcher.lock")))
            return 0
    except Exception:
        _single_lock = None






    def _migrate_data():
        try:
            ok, msg = platform_utils.ensure_data_link()
            if not ok:
                print("[data] 数据目录仍在用户目录：%s" % msg)
        except Exception as e:
            print("[data] 数据目录搬迁跳过：%s" % e)


    try:
        app.setQuitOnLastWindowClosed(False)
    except Exception:
        pass
    _warm_net()
    cfg = Config()



    try:
        _f = QFont()
        _fam = platform_utils.font_families()
        if _fam:
            try:
                _f.setFamilies(_fam)
            except Exception:
                _f.setFamily(_fam[0])
        _f.setPixelSize(14)
        app.setFont(_f)
    except Exception as _e:
        print("[style] 设置界面字体失败：%s" % _e)
    qss_text = style.qss(cfg.get("theme") or "dark",
                         cfg.get("ui_accent") or "blue",
                         cfg.get("ui_button") or "round")
    i18n.set_language(cfg.get("language") or "zh_CN")

    try:
        qtzh.install()
    except Exception:
        pass
    app.setApplicationName(i18n.tr("app_title"))


    try:
        import faulthandler

        log_dir = os.path.expanduser("~/.simple_mc_launcher")
        os.makedirs(log_dir, exist_ok=True)
        _crash_fp = open(os.path.join(log_dir, "crash.log"), "a",
                         buffering=1, encoding="utf-8")
        faulthandler.enable(file=_crash_fp, all_threads=True)
    except Exception:
        _crash_fp = None




    def _excepthook(etype, value, tb):
        import traceback

        try:
            with open(os.path.join(os.path.expanduser("~/.simple_mc_launcher"),
                                   "crash.log"), "a", encoding="utf-8") as f:
                f.write("\n=== %s 未捕获异常 %s ===\n"
                        % (time.strftime("%Y-%m-%d %H:%M:%S"),
                           getattr(etype, "__name__", etype)))
                traceback.print_exception(etype, value, tb, file=f)
        except Exception:
            pass
        try:
            print("".join(traceback.format_exception(etype, value, tb)))
        except Exception:
            pass

    sys.excepthook = _excepthook
    try:
        def _thread_hook(args):
            _excepthook(args.exc_type, args.exc_value, args.exc_traceback)

        threading.excepthook = _thread_hook
    except Exception:
        pass



    try:
        import ctypes

        ctypes.windll.kernel32.SetErrorMode(0x0001 | 0x0002)
        ctypes.windll.kernel32.SetThreadErrorMode(0x0001 | 0x0002, None)
    except Exception:
        pass

    icon_name = "sword.ico" if platform_utils.WINDOWS else "sword_preview.png"
    icon_path = _resource(os.path.join("assets", icon_name))
    fallback = _resource(os.path.join("assets", "sword_preview.png"))
    icon = QIcon(icon_path) if os.path.exists(icon_path) else QIcon()
    if icon.isNull() or not icon.availableSizes():

        if os.path.exists(fallback):
            icon = QIcon(fallback)
        if icon.isNull() or not icon.availableSizes():
            pm = QPixmap(64, 64)
            pm.fill(QColor("#2F6F3E"))
            icon = QIcon(pm)
    app.setWindowIcon(icon)



    try:
        if platform_utils.WINDOWS:
            from core import taskbar

            taskbar.apply(icon_path)
    except Exception:
        pass



    def _shortcut():




        try:
            time.sleep(2.0)
        except Exception:
            pass
        try:
            r = shortcut.repair_shortcuts()
            if r.get("removed"):
                print("[shortcut] 已清理旧图标：%s" % r["removed"])
            if r.get("desktop"):
                print("[shortcut] 桌面入口：%s" % r["desktop"])
        except Exception as e:
            try:
                shortcut._log("后台核对异常：%r" % e)
            except Exception:
                pass

    threading.Thread(target=_shortcut, name="shortcut", daemon=True).start()




    splash = None
    try:
        from PySide6.QtCore import Qt as _Qt
        from PySide6.QtGui import QPainter as _QPainter
        from PySide6.QtWidgets import QSplashScreen as _QSplash

        pm_splash = QPixmap(460, 220)
        pm_splash.fill(QColor("#16171b"))
        _p = _QPainter(pm_splash)
        _p.setRenderHint(_QPainter.Antialiasing, True)
        _f1 = QFont()
        _f1.setPixelSize(22)
        _f1.setBold(True)
        _p.setFont(_f1)
        _p.setPen(QColor("#e9eaee"))
        _p.drawText(pm_splash.rect().adjusted(0, 26, 0, -92), _Qt.AlignCenter,
                    "OMC 启动器")
        _f2 = QFont()
        _f2.setPixelSize(12)
        _p.setFont(_f2)
        _p.setPen(QColor("#8b8e96"))
        _p.drawText(pm_splash.rect().adjusted(0, 78, 0, -38), _Qt.AlignCenter,
                    "正在启动，请稍等…")
        _p.end()
        splash = _QSplash(pm_splash)
        splash.setWindowFlag(_Qt.WindowStaysOnTopHint, True)
        splash.setWindowFlag(_Qt.FramelessWindowHint, True)
        splash.show()
        app.processEvents()
    except Exception:
        splash = None


    try:
        from core import watchdog
        watchdog.attach(app)
    except Exception as _e:
        print("watchdog 启动失败:", _e)



    app.setStyleSheet(qss_text)

    win = MainWindow(cfg)


    try:
        if not icon.isNull():
            win.setWindowIcon(icon)
    except Exception:
        pass
    win.show()

    try:
        threading.Thread(target=_migrate_data, name="data-migrate",
                         daemon=True).start()
    except Exception:
        pass
    if splash is not None:
        try:
            splash.finish(win)
        except Exception:
            try:
                splash.close()
            except Exception:
                pass
    try:
        from PySide6.QtCore import QTimer as _QT
        _QT.singleShot(0, win._play_intro_anim)
    except Exception:
        pass



    def _freeze_gc():
        try:
            import gc
            gc.collect()
            gc.freeze()
        except Exception:
            pass

    QTimer.singleShot(2500, _freeze_gc)

    code = app.exec_()
    try:
        win._persist_ui_state()
    except Exception:
        pass
    os._exit(code)


if __name__ == "__main__":
    main()
