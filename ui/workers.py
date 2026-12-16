
import hashlib
import os
import re
import threading
from concurrent.futures import ThreadPoolExecutor

from PySide6.QtCore import QThread, Signal

from core import (auth, avguard, downloader, frienddir, friends2, loaders,
                  modpack, modrinth, mods, worlds)


class BaseWorker(QThread):

    def __init__(self):
        super().__init__()
        self._cancel = threading.Event()

    def cancel(self):
        self._cancel.set()

    def cancelled(self):
        return self._cancel.is_set()


class AvWhitelistWorker(BaseWorker):

    done = Signal(bool, str)

    def run(self):
        try:
            ok, msg = avguard.add_exclusion()
        except Exception as e:
            ok, msg = False, str(e)
        self.done.emit(ok, msg)


class FriendSearchWorker(BaseWorker):

    done = Signal(list)

    def __init__(self, query, local_names):
        super().__init__()
        self.query = query
        self.local_names = list(local_names or [])

    def run(self):
        try:
            hits = frienddir.search(self.query, self.local_names)
        except Exception:
            hits = []
        self.done.emit(hits)


class FriendRequestWorker(BaseWorker):

    done = Signal(bool, str)

    def __init__(self, me, peer):
        super().__init__()
        self.me = me
        self.peer = peer

    def run(self):
        try:
            ok, msg = friends2.send_request(self.me, self.peer)
        except Exception as e:
            ok, msg = False, str(e)
        self.done.emit(ok, msg)


class ModrinthSearchWorker(BaseWorker):
    done = Signal(list, int)
    failed = Signal(str)

    def __init__(self, kind, mc, query, loader=None, offset=0, category=None):
        super().__init__()
        self.kind = kind
        self.mc = mc
        self.query = query
        self.loader = loader
        self.offset = offset
        self.category = category

    def run(self):
        try:
            hits, total = modrinth.search(self.kind, self.mc, self.query,
                                          self.loader, offset=self.offset,
                                          category=self.category)
            self.done.emit(hits, total)
        except Exception as e:
            self.failed.emit(str(e))


class ModrinthDownloadWorker(BaseWorker):
    log = Signal(str)
    progress = Signal(int, int)
    done = Signal(str)
    failed = Signal(str)

    def __init__(self, pid, mc, loader, dest_dir, project_type="mod"):
        super().__init__()
        self.pid = pid
        self.mc = mc
        self.loader = loader
        self.dest_dir = dest_dir
        self.project_type = project_type

    def run(self):
        try:
            path = modrinth.download_project(
                self.pid, self.mc, self.loader, self.dest_dir,
                log=lambda m: self.log.emit(m),
                progress_cb=lambda cur, tot: self.progress.emit(cur, tot),
                project_type=self.project_type)
            self.done.emit(path)
        except Exception as e:
            self.failed.emit(str(e))


class FabricApiInstallWorker(BaseWorker):

    log = Signal(str)
    progress = Signal(int, int)
    done = Signal(str)
    failed = Signal(str)

    MAVEN = "https://maven.fabricmc.net/net/fabricmc/fabric-api/fabric-api"

    def __init__(self, mc, mods_dir):
        super().__init__()
        self.mc = mc or ""
        self.mods_dir = mods_dir

    def run(self):
        try:
            os.makedirs(self.mods_dir, exist_ok=True)
        except Exception:
            self.failed.emit("建不了 mods 目录：%s" % self.mods_dir)
            return
        path = ""
        try:
            path = modrinth.download_project(
                "fabric-api", self.mc, "fabric", self.mods_dir,
                log=lambda m: self.log.emit(m),
                progress_cb=lambda cur, tot: self.progress.emit(cur, tot))
        except Exception as e:
            self.log.emit("Modrinth 源没下成（%s），改用 Fabric 官方 maven" % e)
        if not self._valid(path):
            try:
                path = self._from_maven()
            except Exception as e:
                self.failed.emit("两个源都没拿到 Fabric API：%s" % e)
                return
        if not self._valid(path):
            self.failed.emit("下到的文件不完整或版本不对：%s"
                             % os.path.basename(str(path)))
            return
        self.done.emit(path)

    def _valid(self, path):
        try:
            if not path or not os.path.isfile(path) or os.path.getsize(path) <= 300000:
                return False
            if self.mc and ("+" + self.mc) not in os.path.basename(str(path)):
                return False
            return True
        except Exception:
            return False

    def _from_maven(self):
        from core import http
        meta = http.fetch_text(self.MAVEN + "/maven-metadata.xml", "official",
                               timeout=20)
        vers = re.findall(r"<version>(.+?)</version>", meta or "")
        hits = [v for v in vers if v.endswith("+" + self.mc)]
        if not hits:
            raise RuntimeError("maven 上没有 MC %s 对应的 Fabric API" % self.mc)
        ver = hits[-1]
        url = "%s/%s/fabric-api-%s.jar" % (self.MAVEN, ver, ver)
        dest = os.path.join(self.mods_dir, "fabric-api-%s.jar" % ver)
        self.log.emit("改用官方 maven：fabric-api-%s.jar" % ver)
        http.download_file(url, dest, "official", timeout=30,
                           progress=lambda cur, tot: self.progress.emit(cur, tot))
        return dest


class ModpackInstallWorker(BaseWorker):
    log = Signal(str)
    progress = Signal(int, int)
    stage = Signal(str, int)
    done = Signal(str)
    failed = Signal(str)

    def __init__(self, slug, game_dir, java_path=""):
        super().__init__()
        self.slug = slug
        self.game_dir = game_dir
        self.java_path = java_path

    def run(self):
        try:
            vid = modpack.install(
                self.slug, self.game_dir, self.java_path,
                log=lambda m: self.log.emit(m),
                progress=lambda cur, tot: self.progress.emit(cur, tot),
                stage=lambda name, pct: self.stage.emit(name, pct))
            self.done.emit(str(vid))
        except Exception as e:
            self.failed.emit(str(e))


class ModpackIconUrlWorker(BaseWorker):
    done = Signal(list)

    def __init__(self, slugs):
        super().__init__()
        self.slugs = list(slugs or [])

    def run(self):
        jobs = []
        for i, slug in enumerate(self.slugs):
            if self.cancelled():
                break
            try:
                info = modpack.project_info(slug)
                url = info.get("icon_url") or ""
                if url:
                    jobs.append((i, url))
            except Exception:
                continue
        self.done.emit(jobs)


class WorldUrlWorker(BaseWorker):
    log = Signal(str)
    progress = Signal(int, int)
    done = Signal(str)
    failed = Signal(str)

    def __init__(self, url, game_dir):
        super().__init__()
        self.url = url
        self.game_dir = game_dir

    def run(self):
        try:
            name = worlds.install_from_url(
                self.url, self.game_dir,
                log=lambda m: self.log.emit(m),
                progress=lambda cur, tot: self.progress.emit(cur, tot))
            self.done.emit(str(name))
        except Exception as e:
            self.failed.emit(str(e))


class JavaDownloadWorker(BaseWorker):
    log = Signal(str)
    progress = Signal(int, int)
    done = Signal(str)
    failed = Signal(str)

    def __init__(self, major=17):
        super().__init__()
        self.major = major

    def run(self):
        try:
            from core import java_download
            path = java_download.install_java(
                self.major,
                log=lambda m: self.log.emit(m),
                progress=lambda cur, tot: self.progress.emit(cur, tot))
            self.done.emit(path)
        except Exception as e:
            self.failed.emit(str(e))


class WorldImportWorker(BaseWorker):
    log = Signal(str)
    done = Signal(str)
    failed = Signal(str)

    def __init__(self, path, game_dir):
        super().__init__()
        self.path = path
        self.game_dir = game_dir

    def run(self):
        try:
            name = worlds.import_save(self.path, self.game_dir,
                                      log=lambda m: self.log.emit(m))
            self.done.emit(name)
        except Exception as e:
            self.failed.emit(str(e))


class LoaderVersionsWorker(BaseWorker):
    done = Signal(list, list)
    failed = Signal(str)

    def __init__(self, kind, mc, mirror="official"):
        super().__init__()
        self.kind = kind
        self.mc = mc
        self.mirror = mirror

    def run(self):
        try:
            versions, recommended = loaders.list_versions(self.kind, self.mc, self.mirror)
            self.done.emit(versions, recommended)
        except Exception as e:
            self.failed.emit(str(e))


class LoaderInstallWorker(BaseWorker):
    log = Signal(str)
    progress = Signal(int, int, float)
    done = Signal(str)
    failed = Signal(str)

    def __init__(self, kind, mc, ver, game_dir, java_path, mirror="official"):
        super().__init__()
        self.kind = kind
        self.mc = mc
        self.ver = ver
        self.game_dir = game_dir
        self.java_path = java_path
        self.mirror = mirror

    def run(self):
        try:
            vid = loaders.install(self.kind, self.mc, self.ver, self.game_dir,
                                  self.java_path,
                                  log=lambda m: self.log.emit(m),
                                  progress=lambda c, t, s=0.0: self.progress.emit(
                                      int(c), int(t), float(s)),
                                  mirror=self.mirror)
            self.done.emit(vid)
        except Exception as e:
            self.failed.emit(str(e))


class ModsWorker(BaseWorker):
    log = Signal(str)
    progress = Signal(int, int)
    done = Signal(list)
    failed = Signal(str)

    def __init__(self, paths, game_dir, mirror="official"):
        super().__init__()
        self.paths = paths
        self.game_dir = game_dir
        self.mirror = mirror

    def run(self):
        try:
            result = mods.install_paths(
                self.paths, self.game_dir,
                log=lambda m: self.log.emit(m),
                progress=lambda c, t: self.progress.emit(c, t),
                mirror=self.mirror,
            )
            self.done.emit(result)
        except Exception as e:
            self.failed.emit(str(e))


class LoginWorker(QThread):
    log = Signal(str)
    need_code = Signal()
    success = Signal(dict)
    failed = Signal(str)

    def __init__(self):
        super().__init__()
        self._code = None
        self._event = threading.Event()

    def run(self):
        try:
            account = auth.login_interactive(log=lambda m: self.log.emit(m),
                                             ask_code=self._ask_code)
            self.success.emit(account)
        except Exception as e:
            self.failed.emit(str(e))

    def _ask_code(self):
        self._event.clear()
        self.need_code.emit()
        self._event.wait(timeout=300)
        return self._code or ""

    def provide_code(self, text):
        self._code = text
        self._event.set()


class DeviceLoginWorker(QThread):
    log = Signal(str)
    code_ready = Signal(str, str)
    success = Signal(dict)
    failed = Signal(str)

    def __init__(self):
        super().__init__()
        self._cancelled = False

    def cancel(self):
        self._cancelled = True

    def run(self):
        try:
            account = auth.device_login(
                log=lambda m: self.log.emit(m),
                on_code=lambda c, u: self.code_ready.emit(c, u),
                is_cancelled=lambda: self._cancelled)
            self.success.emit(account)
        except Exception as e:
            self.failed.emit(str(e))


class ThirdLoginWorker(QThread):
    log = Signal(str)
    success = Signal(dict)
    failed = Signal(str)

    def __init__(self, api_url, username, password):
        super().__init__()
        self.api_url = api_url
        self.username = username
        self.password = password

    def run(self):
        try:
            from core import yggdrasil
            self.log.emit("正在连接服务器...")
            account = yggdrasil.authenticate(
                self.api_url, self.username, self.password)
            self.log.emit("正在准备登录组件...")
            yggdrasil.ensure_injector(log=lambda m: self.log.emit(m))
            auth.save_account(account)
            self.success.emit(account)
        except Exception as e:
            self.failed.emit(str(e))


class LanDetectWorker(QThread):
    found = Signal(list)

    def __init__(self, full=False, parent=None):
        super().__init__(parent)
        self.full = full

    def run(self):
        try:
            from core import lan
            rooms = lan.detect_rooms(full=self.full)
        except Exception:
            rooms = []
        self.found.emit(rooms)


class PublicStatusWorker(QThread):
    done = Signal(object)

    def __init__(self, host, port, parent=None):
        super().__init__(parent)
        self.host = host
        self.port = port

    def run(self):
        try:
            from core import pubserver
            result = pubserver.ping(self.host, self.port, timeout=4)
        except Exception as e:
            result = {"online": False, "players": 0, "max_players": 0,
                      "version": "", "motd": "", "latency_ms": 0,
                      "error": str(e) or "连接失败"}
        self.done.emit(result)


class NetCheckWorker(QThread):
    done = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)

    def run(self):
        try:
            from core import netcheck
            result = netcheck.check()
        except Exception as e:
            result = {"error": "%s: %s" % (type(e).__name__, e)}
        self.done.emit(result)


class RoomStartWorker(QThread):
    log = Signal(str)
    ready = Signal(object)
    failed = Signal(str)

    def __init__(self, game_dir, vid, version_data, mirror, java_path,
                 memory_mb, rcon_pwd, motd=None):
        super().__init__()
        self.args = (game_dir, vid, version_data, mirror, java_path,
                     memory_mb, rcon_pwd)
        self.motd = motd

    def run(self):
        from core import lan
        game_dir, vid, version_data, mirror, java_path, memory_mb, pwd = self.args
        try:
            lan.ensure_server(game_dir, vid, version_data, mirror,
                              log=lambda m: self.log.emit(m))
            server = lan.ServerProcess(game_dir, vid, java_path, memory_mb)
            server.start(pwd, log=lambda m: self.log.emit(m), motd=self.motd)
            self.ready.emit(server)
        except Exception as e:
            self.failed.emit(str(e))


class RoomMetaWorker(QThread):

    ready = Signal(object)
    failed = Signal(str)

    def __init__(self, rooms):
        super().__init__()
        self.rooms = rooms or []

    def run(self):
        from core import lanroom
        out = []
        for r in self.rooms:
            ip = r.get("ip") or "127.0.0.1"
            try:
                port = int(r.get("port") or 25565)
            except Exception:
                continue
            meta = None
            cover = None
            try:
                meta = lanroom.fetch_meta(ip, port)
                if meta and meta.get("cover"):
                    cover = lanroom.fetch_cover(
                        ip, port, meta_port=meta.get("meta_port"))
            except Exception:
                meta, cover = None, None
            out.append((ip, port, meta, cover))
        self.ready.emit(out)


class UpdateWorker(QThread):

    done = Signal(object)
    failed = Signal(str)

    def __init__(self, url=None):
        super().__init__()
        self.url = (url or "").strip() or None

    def run(self):
        from core import update
        try:
            self.done.emit(update.check(self.url))
        except Exception as e:
            self.failed.emit(str(e))


class LatestVersionWorker(QThread):

    done = Signal(object)
    failed = Signal(str)

    def run(self):
        try:
            from core import latest
            from concurrent.futures import ThreadPoolExecutor
            info = latest.latest_versions()
            ver, snap = info.get("release") or "", info.get("snapshot") or ""
            with ThreadPoolExecutor(max_workers=2) as ex:
                f1 = ex.submit(latest.get_cover, ver)
                f2 = ex.submit(latest.get_cover, snap) if snap else None
                info["cover"] = f1.result()
                info["snapshot_cover"] = f2.result() if f2 else ""
            self.done.emit(info)
        except Exception as e:
            self.failed.emit(str(e))


class UpdateDownloadWorker(BaseWorker):
    log = Signal(str)
    progress = Signal(int, int)
    stage = Signal(str, int)
    done = Signal(str, str)
    failed = Signal(str)

    def __init__(self, url):
        super().__init__()
        self.url = url

    def run(self):
        try:
            from core import updater
            payload, work = updater.download_package(
                self.url,
                log=lambda m: self.log.emit(m),
                progress=lambda cur, tot: self.progress.emit(cur, tot),
                stage=lambda name, pct: self.stage.emit(name, int(pct)))
            self.done.emit(payload, work)
        except Exception as e:
            self.failed.emit(str(e))


class ModrinthIconWorker(QThread):
    icon_ready = Signal(int, object)

    def __init__(self, jobs, workers=6):
        super().__init__()
        self.jobs = jobs
        self.workers = workers

    def _cache_dir(self):
        d = os.path.join(os.path.expanduser("~"), ".simple_mc_launcher",
                         "iconcache")
        try:
            os.makedirs(d, exist_ok=True)
        except Exception:
            return None
        return d

    def _fetch(self, idx, url):
        from core import http
        cache = self._cache_dir()
        key = hashlib.sha1(url.encode("utf-8")).hexdigest()
        path = os.path.join(cache, key) if cache else None
        if path and os.path.exists(path):
            try:
                with open(path, "rb") as f:
                    self.icon_ready.emit(idx, f.read())
                    return
            except Exception:
                pass
        try:
            data = http._read_url(url, "official", timeout=10, retries=2)
        except Exception:
            return
        if not data:
            return
        if path:
            try:
                with open(path, "wb") as f:
                    f.write(data)
            except Exception:
                pass
        self.icon_ready.emit(idx, data)

    def run(self):
        if not self.jobs:
            return
        with ThreadPoolExecutor(max_workers=self.workers) as pool:
            for idx, url in self.jobs:
                pool.submit(self._fetch, idx, url)


class VersionListWorker(QThread):
    versions = Signal(list)
    failed = Signal(str)

    def __init__(self, mirror):
        super().__init__()
        self.mirror = mirror

    def run(self):
        try:
            self.versions.emit(downloader.list_versions(self.mirror))
        except Exception as e:
            self.failed.emit(str(e))


class InstallWorker(QThread):
    log = Signal(str)
    progress = Signal(int, int)
    finished_ok = Signal(str)
    failed = Signal(str)

    def __init__(self, game_dir, mirror, version_id, manifest_url):
        super().__init__()
        self.game_dir = game_dir
        self.mirror = mirror
        self.version_id = version_id
        self.manifest_url = manifest_url
        self.installer = None

    def run(self):
        try:
            self.installer = downloader.Installer(
                self.game_dir, self.mirror,
                log=lambda m: self.log.emit(m),
                progress=lambda c, t: self.progress.emit(c, t),
            )
            json_path = self.installer.install(self.version_id, self.manifest_url)
            self.finished_ok.emit(json_path)
        except Exception as e:
            self.failed.emit(str(e))

    def cancel(self):
        if self.installer:
            self.installer.cancel()


class ImportWorker(BaseWorker):

    log = Signal(str)
    done = Signal(list)

    def __init__(self, paths, game_dir):
        super().__init__()
        self.paths = list(paths or [])
        self.game_dir = game_dir

    def run(self):
        try:
            from core import importer
            res = importer.import_all(
                self.paths, self.game_dir,
                log=lambda m: self.log.emit(m))
            self.done.emit(res)
        except Exception as e:
            self.done.emit([(p, "unknown", False, "导入出错：%s" % e)
                            for p in self.paths])


class ProjectVersionsWorker(BaseWorker):

    done = Signal(list)
    failed = Signal(str)

    def __init__(self, project_id):
        super().__init__()
        self.project_id = project_id

    def run(self):
        try:
            rows = modrinth.project_versions(self.project_id, None, None) or []
            self.done.emit(rows)
        except Exception as e:
            self.failed.emit(str(e))


class FileDownloadWorker(BaseWorker):

    progress = Signal(int, int)
    done = Signal(str)
    failed = Signal(str)

    def __init__(self, url, dest, size=None, sha1=None):
        super().__init__()
        self.url = url
        self.dest = dest
        self.size = size
        self.sha1 = sha1

    def run(self):
        try:
            from core import http
            http.download_file(
                self.url, self.dest, "official",
                progress=lambda c, t: self.progress.emit(c, t or 0),
                size=self.size, sha1=self.sha1)
            self.done.emit(self.dest)
        except Exception as e:
            self.failed.emit(str(e))


class WorldMapWorker(BaseWorker):

    done = Signal(str, dict)
    failed = Signal(str)

    def __init__(self, world_dir, out_png, max_regions=9, scale=2):
        super().__init__()
        self.world_dir = world_dir
        self.out_png = out_png
        self.max_regions = max_regions
        self.scale = scale

    def run(self):
        try:
            from core import seedmap
            grid, info = seedmap.scan_world(self.world_dir, self.max_regions)
            if not grid:
                self.failed.emit("这个存档里还没有已生成的区块（或版本不认识）。")
                return
            w, h, n = seedmap.render_png(grid, self.out_png, self.scale)
            info.update({"w": w, "h": h, "pixels": n})
            self.done.emit(self.out_png, info)
        except Exception as e:
            self.failed.emit(str(e))


class SeedStructWorker(BaseWorker):

    done = Signal(object)
    failed = Signal(str)

    def __init__(self, version, seed, radius=3000):
        super().__init__()
        self.version = version
        self.seed = int(seed)
        self.radius = int(radius)

    def run(self):
        try:
            from core import seedcalc
            data = seedcalc.find_structures(self.version, self.seed,
                                            self.radius)
            self.done.emit(data)
        except Exception as e:
            self.failed.emit(str(e))


class SeedBiomeMapWorker(BaseWorker):

    done = Signal(str, dict)
    failed = Signal(str)

    def __init__(self, version, seed, center_x, center_z, size, out_png,
                 scale=4, marks=None):
        super().__init__()
        self.version = version
        self.seed = int(seed)
        self.center_x = int(center_x)
        self.center_z = int(center_z)
        self.size = int(size)
        self.out_png = out_png
        self.scale = int(scale)
        self.marks = marks or []

    def run(self):
        try:
            from core import seedcalc
            half = self.size // 2
            x0 = self.center_x - half
            z0 = self.center_z - half
            data = seedcalc.biome_grid(self.version, self.seed, x0, z0,
                                       self.size // self.scale,
                                       self.size // self.scale, self.scale)
            w, h = seedcalc.render_biome_png(data, self.out_png, x0, z0,
                                             self.marks)
            legend = data.get("legend") or {}
            names = sorted(set(legend.values()))
            self.done.emit(self.out_png, {
                "w": w, "h": h, "x0": x0, "z0": z0,
                "scale": self.scale, "biomes": names,
            })
        except Exception as e:
            self.failed.emit(str(e))


class ExportPackWorker(BaseWorker):

    progress = Signal(int, int)
    log = Signal(str)
    done = Signal(str, int, int)
    failed = Signal(str)

    def __init__(self, game_dir, out_zip, name="我的整合包",
                 include_resourcepacks=True, include_shaders=True):
        super().__init__()
        self.game_dir = game_dir
        self.out_zip = out_zip
        self.name = name
        self.include_resourcepacks = include_resourcepacks
        self.include_shaders = include_shaders

    def run(self):
        try:
            from core import export_pack
            path, count, size = export_pack.export_pack(
                self.game_dir, self.out_zip, self.name,
                progress=lambda d, t, m: (self.progress.emit(d, t),
                                          self.log.emit(m)),
                include_resourcepacks=self.include_resourcepacks,
                include_shaders=self.include_shaders)
            self.done.emit(path, count, size)
        except Exception as e:
            self.failed.emit(str(e))


class FriendSyncWorker(BaseWorker):

    done = Signal(list, list)

    def __init__(self, me, since="30m"):
        super().__init__()
        self.me = me
        self.since = since

    def run(self):
        msgs, orders = [], []
        try:
            from core import friends2
            msgs = friends2.poll(self.me, since=self.since)
        except Exception:
            msgs = []
        try:
            from core import moderation
            orders = moderation.orders(self.me, since="2d")
        except Exception:
            orders = []
        if not self.cancelled():
            self.done.emit(msgs, orders)
