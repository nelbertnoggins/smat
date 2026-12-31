"""Screened HTTPS reads. No credential store, redirects or query strings."""

import hashlib
import ipaddress
import json
import re
import socket
import subprocess
import time
from urllib.parse import urlsplit

from .acquisition import DOCUMENTS, RESOURCES, TOOLING, Origins, hostname

TEXT = (b"text/plain", b"text/markdown", b"text/html", b"application/json")
# PyPI serves some pinned wheels as binary/octet-stream, others as application/*.
DISTRIBUTIONS = (
    b"application/octet-stream", b"binary/octet-stream", b"application/zip", b"application/gzip"
)


def digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def summary(snapshots):
    return [
        {
            "index": i,
            "sha256": digest(s),
            **{k: v for k, v in s.items() if k != "content"},
        }
        for i, s in enumerate(snapshots)
    ]


def destination(url, origins, recommended):
    """Check exact destination before DNS, including on object cache hits."""
    if (
        not re.fullmatch(r"https://[a-zA-Z0-9.-]+(?:/[a-zA-Z0-9._~%/+,-]*)?", url)
        or len(url) > 512
    ):
        raise ValueError(
            "Supply a plain HTTPS URL without query, credentials, port or fragment"
        )
    host = hostname(urlsplit(url).hostname)
    origins.require(host, recommended)
    return host


def _get(url, host, limit, types, *, active=None):
    """Pin a screened IPv4 address but verify TLS by name."""
    try:
        addresses = [
            ipaddress.IPv4Address(a[4][0])
            for a in socket.getaddrinfo(host, 443, socket.AF_INET, socket.SOCK_STREAM)
        ]
        if not addresses or any(
            not ip.is_global or ip.is_multicast or ip.is_reserved for ip in addresses
        ):
            raise ValueError("Web destination is not public")
        # curl -q first: no user config. No -L, proxies, cookies, auth or compression.
        args = [
            "curl",
            "-q",
            "--silent",
            "--path-as-is",
            "--globoff",
            "--fail",
            "--proto",
            "=https",
            "--noproxy",
            "*",
            "--resolve",
            f"{host}:443:{addresses[0]}",
            "--max-time",
            "15",
            "--max-filesize",
            str(limit),
            "--write-out",
            "\n%{response_code}\n%{content_type}",
            "--url",
            url,
        ]
        env = {"PATH": "/usr/bin:/bin"}
        if active is None:
            output = subprocess.run(
                args, env=env, capture_output=True, timeout=20, check=True
            ).stdout
        else:
            if not active():
                raise TimeoutError
            with subprocess.Popen(
                args,
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
            ) as proc:
                try:
                    deadline = time.monotonic() + 20
                    while True:
                        try:
                            output, _ = proc.communicate(timeout=0.25)
                            break
                        except subprocess.TimeoutExpired:
                            if time.monotonic() >= deadline or not active():
                                raise TimeoutError
                    if proc.returncode:
                        raise ValueError("Public transfer failed or exceeded size limit")
                finally:
                    if proc.poll() is None:
                        proc.kill()
        body, status, mime = output.rsplit(b"\n", 2)
        if (
            status != b"200"
            or len(body) > limit
            or mime.split(b";")[0].lower() not in types
        ):
            raise ValueError(
                "Expected a complete response of a permitted size and type without redirects"
            )
        return body
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError("Cannot fetch approved web source") from exc


def web(url, *, documents=Origins(policy="public")):
    """Explicit operator snapshots stay independent of peer lookup filters."""
    host = destination(url, documents, DOCUMENTS)
    body = _get(url, host, 65536, TEXT)
    try:
        return {
            "kind": "web",
            "url": url,
            "fetched_at": int(time.time()),
            "content": body.decode(),
        }
    except UnicodeError as exc:
        raise ValueError("Cannot fetch approved web source") from exc


def acquire(store, filters, kind, url, sha256):
    """Stage 11.4 small-object preflight only, not a peer grant or SDK transfer.

    The caller must authorize the operation separately. Never start a job here.
    Require the destination even on a hit; offline reuse is a separate operation.
    """
    if kind == "tooling":
        host = destination(url, filters.tooling, TOOLING)
        types = DISTRIBUTIONS + (b"application/json",)
    elif kind == "resources":
        host = destination(url, filters.resources, RESOURCES)
        types = TEXT
    else:
        raise ValueError("Unknown acquisition kind")

    def chunks():
        yield _get(url, host, min(store.limit, 9 * 1024 * 1024), types)

    return store.put(sha256, chunks())
