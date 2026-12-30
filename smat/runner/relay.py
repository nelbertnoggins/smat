"""Inside the app: bridge private Unix clients over a single docker exec stdio."""

import fcntl
import os
import select
import socketserver
import sys
import threading
from pathlib import Path
from uuid import uuid4

from smat.jobs import MAX, SOCKET

clients = {}
lock = threading.Lock()


def send(key, data):
    with lock:
        sys.stdout.buffer.write(key + b" " + data)
        sys.stdout.buffer.flush()


class Client(socketserver.StreamRequestHandler):
    def handle(self):
        self.connection.settimeout(15)
        self.wfile.write(sys.argv[1].encode() + b"\n")
        line = self.rfile.readline(MAX + 1)
        if not line.endswith(b"\n") or len(line) > MAX:
            return
        key = uuid4().hex.encode()
        clients[key] = self
        try:
            send(key, line)
            while key in clients:
                if select.select([self.connection], [], [], 0.1)[0]:
                    send(key, b"cancel\n")
                    return
        finally:
            clients.pop(key, None)


def read():
    for line in sys.stdin.buffer:
        key, body = line.split(b" ", 1)
        if client := clients.get(key):
            try:
                client.wfile.write(body)
            except OSError:
                pass
            finally:
                clients.pop(key, None)
    server.shutdown()


if __name__ == "__main__":
    os.umask(0o077)
    with open(SOCKET + ".lock", "a") as guard:
        fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
        Path(SOCKET).unlink(missing_ok=True)
        with socketserver.ThreadingUnixStreamServer(SOCKET, Client) as server:
            server.daemon_threads = True
            threading.Thread(target=read, daemon=True).start()
            try:
                server.serve_forever()
            finally:
                Path(SOCKET).unlink(missing_ok=True)
