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
from smat.runner.host import CHUNK, MAX, chunks, receive

clients = {}
lock = threading.Lock()


def send(key, header, source=None, size=0):
    with lock:
        out = sys.stdout.buffer
        out.write(key + b" " + header)
        while size:
            length = min(size, CHUNK)
            try:
                part = source.read(length)
            except OSError:
                part = b""
            if len(part) != length:
                out.write(b"-")
                out.flush()
                return False
            out.write(b"+")
            out.write(part)
            size -= length
        out.flush()
        return True


class Client(socketserver.StreamRequestHandler):
    def handle(self):
        self.connection.settimeout(45)
        self.wfile.write(sys.argv[1].encode() + b"\n")
        line = self.rfile.readline(MAX + 12)
        if not line:  # identity probe
            return
        try:
            _, size = receive(line)
        except (ValueError, OSError):
            return
        key = uuid4().hex.encode()
        clients[key] = self
        try:
            if not send(key, line, self.rfile, size):
                return
            while key in clients:
                if select.select([self.connection], [], [], 0.1)[0]:
                    send(key, b"cancel\n")
                    return
        finally:
            clients.pop(key, None)


def read():
    while line := sys.stdin.buffer.readline(MAX + 48):
        key, body = line.split(b" ", 1)
        _, size = receive(body)
        client = clients.get(key)
        parts = chunks(sys.stdin.buffer, size)
        try:
            if client:
                client.wfile.write(body)
                for part in parts:
                    client.wfile.write(part)
        except OSError:
            pass
        finally:
            clients.pop(key, None)
            for _ in parts:  # Drain a cancelled response before the next header.
                pass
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
