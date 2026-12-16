
import argparse
import os
import socket
import socketserver
import threading
import time

BUF = 65536
_dump_dir = ""
_dump_on = False


class _Handler(socketserver.BaseRequestHandler):
    def handle(self):
        host, port = self.server.upstream
        try:
            up = socket.create_connection((host, port), timeout=10)
        except Exception as e:
            print("[bridge] 上游连不上 %s:%s -> %s" % (host, port, e))
            return

        tag = "%d" % int(time.time() * 1000)
        if _dump_on:
            self._dump(tag, "client", self.request)

        t = threading.Thread(target=self._pipe, args=(self.request, up, tag, "c2s"),
                             daemon=True)
        t.start()
        self._pipe(up, self.request, tag, "s2c")
        try:
            up.close()
        except Exception:
            pass

    def _dump(self, tag, side, sock):
        try:
            data = sock.recv(512, socket.MSG_PEEK)
            if data:
                os.makedirs(_dump_dir, exist_ok=True)
                p = os.path.join(_dump_dir, "%s_%s.bin" % (tag, side))
                open(p, "wb").write(data)
        except Exception:
            pass

    def _pipe(self, src, dst, tag, name):
        try:
            while True:
                data = src.recv(BUF)
                if not data:
                    break
                dst.sendall(data)
        except Exception:
            pass
        finally:
            try:
                dst.shutdown(socket.SHUT_WR)
            except Exception:
                pass


class _Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def serve(upstream_host, upstream_port, listen_port=25565, dump=False):
    global _dump_dir, _dump_on
    _dump_on = dump
    _dump_dir = r"D:\logs\bridge"
    srv = _Server(("127.0.0.1", listen_port), _Handler)
    srv.upstream = (upstream_host, upstream_port)
    print("[bridge] 127.0.0.1:%d -> %s:%d  %s"
          % (listen_port, upstream_host, upstream_port,
             "(记录握手)" if dump else ""))
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--upstream", default="pc.bjdmc.net:25565")
    ap.add_argument("--port", type=int, default=25565)
    ap.add_argument("--dump", action="store_true")
    a = ap.parse_args()
    host, _, port = a.upstream.rpartition(":")
    serve(host, int(port or 25565), a.port, a.dump)


if __name__ == "__main__":
    main()
