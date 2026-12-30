"""Operator-selected HTTPS inputs. No credential store, redirects or model queries."""

import hashlib
import ipaddress
import json
import re
import socket
import subprocess
import time
from urllib.parse import urlsplit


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


def web(url):
    """Fetch one public URL. Pin a screened IPv4 address but verify TLS by name."""
    if (
        not re.fullmatch(r"https://[a-zA-Z0-9.-]+(?:/[a-zA-Z0-9._~%/+,-]*)?", url)
        or len(url) > 512
    ):
        raise ValueError(
            "Supply a plain HTTPS URL without query, credentials, port or fragment"
        )
    u = urlsplit(url)
    host = u.hostname
    if not re.fullmatch(r"(?:[a-z0-9][a-z0-9-]{0,62}\.)+[a-z]{2,63}", host):
        raise ValueError("Expected a public DNS name")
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
        proc = subprocess.run(
            [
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
                "65536",
                "--write-out",
                "\n%{response_code}\n%{content_type}",
                "--url",
                url,
            ],
            env={"PATH": "/usr/bin:/bin"},
            capture_output=True,
            timeout=20,
            check=True,
        )
        body, status, mime = proc.stdout.rsplit(b"\n", 2)
        if (
            status != b"200"
            or len(body) > 65536
            or mime.split(b";")[0].lower()
            not in (b"text/plain", b"text/markdown", b"text/html", b"application/json")
        ):
            raise ValueError(
                "Expected a small UTF-8 text, HTML, Markdown or JSON response without redirects"
            )
        return {
            "kind": "web",
            "url": url,
            "fetched_at": int(time.time()),
            "content": body.decode(),
        }
    except (OSError, subprocess.SubprocessError, UnicodeError) as exc:
        raise ValueError("Cannot fetch approved web source") from exc
