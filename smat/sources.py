"""Screened HTTPS reads. No credential store or query strings."""

import hashlib
import ipaddress
import json
import re
import selectors
import socket
import subprocess
import time
from contextlib import closing
from itertools import chain
from urllib.parse import urljoin, urlsplit

from .acquisition import DOCUMENTS, RESOURCES, TOOLING, OriginDenied, Origins, hostname

BINARY_SECONDS = 300
TEXT_SECONDS = 15
TEXT = (b"text/plain", b"text/markdown", b"text/html", b"application/json")
# PyPI serves some pinned wheels as binary/octet-stream, others as application/*.
DISTRIBUTIONS = (
    b"application/octet-stream", b"binary/octet-stream", b"application/zip", b"application/gzip",
    b"application/x-gzip", b"application/x-xz",
)


class TransferError(ValueError):
    """Receipt-safe classification. Do not include server text, addresses or URLs."""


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
        not re.fullmatch(r"https://[a-zA-Z0-9.-]+(?:/[a-zA-Z0-9._~%/+,@-]*)?", url)
        or len(url) > 512
    ):
        raise ValueError(
            "Supply a plain HTTPS URL without query, credentials, port or fragment"
        )
    host = hostname(urlsplit(url).hostname)
    origins.require(host, recommended)
    return host


def _response(chunks):
    """Read one curl --include header block before exposing any body bytes."""
    header = bytearray()
    for chunk in chunks:
        header.extend(chunk)
        end = header.find(b"\r\n\r\n")
        if end > 32768 or (end < 0 and len(header) > 32768):
            raise TransferError("Response headers too large")
        if end < 0:
            continue
        lines = bytes(header[:end]).split(b"\r\n")
        match = re.fullmatch(rb"HTTP/(?:1\.[01]|2|3) ([0-9]{3})(?: .*)?", lines[0])
        if not match:
            raise TransferError("Invalid HTTP status")
        fields = {}
        for line in lines[1:]:
            name, sep, value = line.partition(b":")
            if not sep or not name or name.strip() != name:
                raise TransferError("Invalid HTTP header")
            key = name.lower()
            if key in (b"location", b"content-type"):
                if key in fields:
                    raise TransferError("Ambiguous HTTP header")
                fields[key] = value.strip(b" \t")
        return int(match[1]), fields, bytes(header[end + 4:])
    raise TransferError("Incomplete HTTP response")


def _chunks(url, host, limit, types, *, active=None, origins=None, redirects=None):
    """Only pinned tooling enables hops. Each request gets a new screened address."""
    seconds = BINARY_SECONDS if b"application/octet-stream" in types else TEXT_SECONDS
    deadline = time.monotonic() + seconds
    seen = {url}
    while True:
        with closing(_request(url, host, limit, deadline, active)) as chunks:
            status, fields, first = _response(chunks)
            if status == 200:
                if fields.get(b"content-type", b"").split(b";")[0].strip().lower() not in types:
                    raise TransferError("Unsupported response media type")
            elif origins is None or status not in (301, 302, 303, 307, 308):
                raise TransferError("Unexpected 3xx response" if 300 <= status < 400 else "Expected HTTP 200")
            for part in chain((first,), chunks):
                limit -= len(part)
                if limit < 0:
                    raise TransferError("Response exceeds byte limit")
                if status == 200 and part:
                    yield part
        if status == 200:
            return
        hop = len(seen)
        reason = f"Redirect {hop} (HTTP {status}): "
        if hop > 3 or not limit:
            raise TransferError(reason + "hop or byte limit exceeded")
        try:
            location = fields.get(b"location", b"").decode("ascii")
            if not re.fullmatch(r"[a-zA-Z0-9._~%/+,@\-:]+", location):
                raise ValueError
            target = urljoin(url, location)
            host = destination(target, origins, TOOLING)
        except OriginDenied:
            raise TransferError(reason + "destination blocked by policy") from None
        except ValueError:
            raise TransferError(reason + "invalid HTTPS destination") from None
        if target in seen:
            raise TransferError(reason + "loop")
        seen.add(target)
        url = target
        if redirects is not None:
            redirects.append(dict(status=status, host=host))


def _request(url, host, limit, deadline, active):
    try:
        addresses = [
            ipaddress.IPv4Address(a[4][0])
            for a in socket.getaddrinfo(host, 443, socket.AF_INET, socket.SOCK_STREAM)
        ]
        if not addresses or any(
            not ip.is_global or ip.is_multicast or ip.is_reserved for ip in addresses
        ):
            raise TransferError("Web destination is not public")
        # curl -q first: no user config. No -L, proxies, cookies, auth or compression.
        # A pinned SDK may take longer than a small JSON response. Bound
        # stalls independently, retaining cancellation and a hard deadline.
        seconds = round(deadline - time.monotonic(), 3)
        if seconds <= 0:
            raise TimeoutError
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
            "--connect-timeout", "10",
            "--speed-time", "15",
            "--speed-limit", "1024",
            "--max-time", f"{seconds:g}",
            "--max-filesize",
            str(limit),
            "--include",
            "--url",
            url,
        ]
        yield from _curl(args, active, seconds)
    except socket.gaierror as exc:
        raise TransferError("Destination resolution failed") from exc
    except (TimeoutError, subprocess.TimeoutExpired) as exc:
        raise TransferError("Transfer interrupted or timed out") from exc
    except (OSError, subprocess.SubprocessError) as exc:
        raise TransferError("Cannot fetch approved web source") from exc


def _curl(args, active, seconds=TEXT_SECONDS):
    """Drain stdout incrementally; poll cancellation even on a silent connection."""
    if active and not active():
        raise TimeoutError
    with subprocess.Popen(
        args, env={"PATH": "/usr/bin:/bin"}, stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
    ) as proc, selectors.DefaultSelector() as events:
        try:
            deadline = time.monotonic() + seconds + 5
            poll = time.monotonic() + 0.25
            events.register(proc.stdout, selectors.EVENT_READ)
            while True:
                now = time.monotonic()
                if now >= deadline:
                    raise TimeoutError
                if now >= poll:
                    if active and not active():
                        raise TimeoutError
                    poll = now + 0.25
                if events.select(0.25):
                    chunk = proc.stdout.read1(65536)
                    if not chunk:
                        break
                    yield chunk
            if code := proc.wait(timeout=1):
                raise TransferError({
                    7: "Connection failed",
                    18: "Incomplete transfer",
                    22: "HTTP error response (4xx or 5xx)",
                    28: "Transfer timed out",
                    35: "TLS connection failed",
                    60: "TLS verification failed",
                    63: "Response exceeds byte limit",
                }.get(code, "Public transfer failed"))
        finally:
            if proc.poll() is None:
                proc.kill()


def _get(url, host, limit, types, *, active=None):
    """Only bounded text/JSON callers need the complete response to parse."""
    return b"".join(_chunks(url, host, limit, types, active=active))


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
    """Stage 11.4 preflight only, not a peer grant.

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

    return store.put(sha256, _chunks(url, host, store.limit, types))
