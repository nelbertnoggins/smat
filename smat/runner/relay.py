"""Inside the app: bridge private Unix clients over a single docker exec stdio."""

import fcntl
import os
import select
import socketserver
import sys
import threading
from pathlib import Path
from uuid import uuid4

from smat.jobs import SOCKET
from smat.runner.host import MAX, receive

clients = {}
lock = threading.Lock()


def send(key, data, attachment=b""):
    with lock:
        sys.stdout.buffer.write(key + b" " + data)
        sys.stdout.buffer.write(attachment)
        sys.stdout.buffer.flush()


class Client(socketserver.StreamRequestHandler):
    def handle(self):
        self.connection.settimeout(15)
        self.wfile.write(sys.argv[1].encode() + b"\n")
        line = self.rfile.readline(MAX + 12)
        if not line:  # identity probe
            return
        try:
            _, data = receive(self.rfile, line)
        except (ValueError, OSError):
            return
        key = uuid4().hex.encode()
        clients[key] = self
        try:
            send(key, line, data)
            while key in clients:
                if select.select([self.connection], [], [], 0.1)[0]:
                    send(key, b"cancel\n")
                    return
        finally:
            clients.pop(key, None)


def read():
    while line := sys.stdin.buffer.readline(MAX + 48):
        key, body = line.split(b" ", 1)
        _, data = receive(sys.stdin.buffer, body)
        if client := clients.get(key):
            try:
                client.wfile.write(body)
                client.wfile.write(data)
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
