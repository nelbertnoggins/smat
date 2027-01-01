"""Stage 11.4 policy and transfer controls. DNS and HTTPS are fixtures."""

import argparse
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from probes.harness import mkdocs_scenario as mkdocs
from probes.harness import pyyaml_scenario as probe
from smat import skill, sources
from smat.acquisition import Acquisition, OriginDenied, Origins, Tooling
from smat.defaults import Defaults
from smat.runner.objects import Store

WHEEL = "https://files.pythonhosted.org/packages/example.whl"
SCHEMA = "https://www.schemastore.org/github-workflow.json"


class MkDocsControl(unittest.TestCase):
    def test_only_exact_pinned_wheel_records_in_any_order(self):
        batch = mkdocs.PINS[:2]
        root = "https://files.pythonhosted.org/packages/01/ab/" + "a" * 60 + "/"
        rows = [[name, size, sha, root + name] for _, name, size, sha in batch]

        def validate(values):
            return mkdocs.validate(batch, "\n".join(map(json.dumps, values)))

        self.assertEqual(validate(reversed(rows)), {r[0]: r[-1] for r in rows})
        first, second = rows
        for bad in (
            [first],
            [first, first],
            [first, [second[0], second[1] + 1, *second[2:]]],
            [first, [*second[:2], "0" * 64, second[-1]]],
            [first, [*second[:3], first[-1]]],
            [first, [*second[:3], second[-1].replace(".org/", ".org.example/")]],
        ):
            with self.subTest(bad=bad), self.assertRaises(RuntimeError):
                validate(bad)


class PyYamlControl(unittest.TestCase):
    def test_partial_registry_pages_and_pin(self):
        url = "https://files.pythonhosted.org/packages/example/" + probe.WHEEL
        item = {
            "filename": probe.WHEEL,
            "packagetype": "bdist_wheel",
            "yanked": False,
            "url": url,
            "digests": {"sha256": probe.PIN},
            "size": 100,
        }
        entries = [{"filename": "other.whl"}, item, {"filename": "later.whl"}]
        text = json.dumps({"urls": entries})
        split = text.index(probe.PIN) + 4
        pages = [{"untrusted_text": text[:split]}]
        self.assertIsNone(probe.select_wheel(pages))
        pages.append({"untrusted_text": text[split:-8]})
        self.assertEqual(
            probe.select_wheel(pages),
            {"url": url, "sha256": probe.PIN, "max_bytes": 100},
        )
        for bad in (
            {"digests": {"sha256": "a" * 64}},
            {"yanked": True},
            {"url": "https://example.com/packages/" + probe.WHEEL},
        ):
            with self.subTest(bad=bad), self.assertRaises(RuntimeError):
                text = json.dumps({"urls": [item | bad]})
                probe.select_wheel([{"untrusted_text": text}])


class Policy(unittest.TestCase):
    def test_trusted_toml_chat_and_cli_pin_whole_filters(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        path = root / "config.toml"
        path.write_text(
            '''
provider = "scripted"
[acquisition.documents]
policy = "custom"
allow = ["docs.example.org"]
[acquisition.tooling]
policy = "extended"
allow = ["Wheels.Example.org", "wheels.example.org"]
deny = ["PyPI.org"]
'''
        )
        with patch("smat.defaults.CONFIG", path):
            settings = Defaults.load()
            self.assertEqual(settings.network, "offline")
            filters = settings.acquisition
            self.assertEqual(filters.tooling.allow, ("wheels.example.org",))
            self.assertNotIn("pypi.org", filters.destinations()["tooling"])
            self.assertIn("files.pythonhosted.org", filters.destinations()["tooling"])
            self.assertEqual(filters.destinations()["documents"], ["docs.example.org"])
            args = skill.command(
                {"name": "submit", "arguments": {"goal": "--acquisition={}"}}, settings
            )
            path.write_text('provider="scripted"')
            (pinned,) = [
                a.split("=", 1)[1] for a in args if a.startswith("--acquisition=")
            ]
            override = Acquisition.model_validate_json(pinned)
            launch = argparse.Namespace(command="start", acquisition=override)
            self.assertEqual(Defaults.load().resolve(launch).acquisition, filters)

    def test_grants_are_explicit_pinned_and_replaceable(self):
        self.assertEqual(Defaults(network="public").tooling, Tooling())
        for settings in (
            {"install": True}, {"reuse": True}, {"acquire": 1}, {"execute": True}
        ):
            with self.assertRaises(ValueError):
                Defaults(tooling=settings)
        with self.assertRaises(ValueError):
            Defaults(
                tooling={"acquire": True},
                acquisition={"tooling": {"policy": "offline"}},
            )
        settings = Defaults(
            provider="scripted", execution="isolated",
            tooling=Tooling(acquire=True, install=True, reuse=True),
        )
        args = skill.command(
            {"name": "submit", "arguments": {"goal": "--tooling={}"}}, settings
        )
        (pinned,) = [a.split("=", 1)[1] for a in args if a.startswith("--tooling=")]
        self.assertEqual(Tooling.model_validate_json(pinned), settings.tooling)
        for replacement in (Tooling(), Tooling(reuse=True)):
            override = argparse.Namespace(command="continue", tooling=replacement)
            self.assertEqual(settings.resolve(override).tooling, replacement)

    def test_reject_malformed_names_and_ambiguous_settings(self):
        for host in (
            "localhost", "*.example.com", "https://example.org", "a..org", "a.org.",
            "a.org/path", "a.b:443", "127.0.0.1", "a-.org", "-a.org", "a.org\n",
            "a" * 64 + ".com", "a.bé", "a@x.org", 1,
        ):
            with self.subTest(host=host), self.assertRaises(ValueError):
                Origins(policy="custom", allow=[host])
        for config in (
            {"tools": {}}, {"documents": {"policy": "any"}},
            {"resources": {"policy": "public", "allow": ["a.org"]}},
            {"tooling": {"policy": "custom"}},
            {"tooling": {"policy": "extended", "allow": "example.org"}},
            {"tooling": {"policy": "offline", "deny": ["a.org"]}},
            {"tooling": {"policy": "public", "deny": ["a.org"] * 65}},
            {"documents": {"policy": "public", "proxy": "x"}},
        ):
            with self.subTest(config=config), self.assertRaises(ValueError):
                Acquisition.model_validate(config)

    def test_exact_names_deny_precedence_no_dns_or_curl(self):
        with (
            patch("smat.sources.socket.getaddrinfo") as dns,
            patch("smat.sources._curl") as curl,
        ):
            for policy, name in (
                (Origins(policy="offline"), "docs.github.com"),
                (Origins(policy="recommended"), "docs.github.com.example.org"),
                (Origins(policy="recommended"), "sub.docs.github.com"),
                (Origins(policy="extended", allow=["a.org"], deny=["a.org"]), "A.org"),
                (Origins(policy="custom", allow=["a.org"]), "docs.github.com"),
                (Origins(policy="public", deny=["a.org"]), "A.ORG"),
            ):
                with self.assertRaises(OriginDenied):
                    sources.web(f"https://{name}/", documents=policy)
            dns.assert_not_called()
            curl.assert_not_called()


class Transfers(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.store = Store(root, "a" * 32, object_limit=100000, task_limit=200000)
        self.filters = Acquisition()
        self.dns = self.enterContext(patch("smat.sources.socket.getaddrinfo"))
        self.dns.return_value = [(None, None, None, None, ("93.184.216.34", 443))]
        self.real_curl = sources._curl
        self.curl = self.enterContext(patch("smat.sources._curl"))

    def test_cancellable_download_verifies_response_and_terminates_curl(self):
        def fetch():
            return sources._get(
                WHEEL, "files.pythonhosted.org", 5, sources.DISTRIBUTIONS, active=lambda: True
            )

        self.curl.return_value = [b"HTTP/2 200 \r\nContent-T", b"ype: application/octet-stream\r\n\r\nab", b"c"]
        with patch("smat.sources.time.monotonic", return_value=10):
            self.assertEqual(fetch(), b"abc")
        cmd = self.curl.call_args.args[0]
        self.assertIn("files.pythonhosted.org:443:93.184.216.34", cmd)
        self.assertEqual(cmd[cmd.index("--max-filesize") + 1], "5")
        self.assertEqual(float(cmd[cmd.index("--max-time") + 1]), self.curl.call_args.args[2])
        self.assertEqual(cmd[cmd.index("--speed-time") + 1], "15")
        self.assertEqual(self.curl.call_args.args[2], 300)
        self.curl.return_value = [b"HTTP/2 200 \r\nContent-Type: text/plain\r\n\r\nok"]
        sources.web("https://example.org/")
        self.assertEqual(self.curl.call_args.args[2], 15)
        for body in (b"HTTP/2 200 \r\nContent-Type: application/zip\r\n\r\n123456", b"HTTP/2 302 \r\nContent-Type: application/zip\r\n\r\nx"):
            self.curl.return_value = [body]
            with self.assertRaises(ValueError):
                fetch()
        running = iter([True, False])
        args = [sys.executable, "-I", "-c", "import time; time.sleep(5)"]
        with self.assertRaises(TimeoutError):
            list(self.real_curl(args, lambda: next(running)))
        args[-1] = "import os; assert set(os.environ) <= {'PATH','LC_CTYPE'}; print('x'*200000)"
        parts = list(self.real_curl(args, None))
        self.assertEqual(sum(map(len, parts)), 200001)
        self.assertLessEqual(max(map(len, parts)), 65536)

    def test_stream_rejects_late_errors_before_publication(self):
        data = b"abc\x00\n" * 16000
        sha = hashlib.sha256(data).hexdigest()
        def interrupted():
            yield b"HTTP/2 200 \r\nContent-Type: application/x-gzip\r\n\r\n"
            yield data
            raise sources.TransferError("Incomplete transfer")

        self.curl.return_value = interrupted()
        with self.assertRaisesRegex(ValueError, "Incomplete transfer"):
            sources.acquire(self.store, self.filters, "tooling", WHEEL, sha)
        self.assertFalse(list(self.store.path.iterdir()))
        self.curl.return_value = [b"HTTP/2 200 \r\nContent-Type: application/x-gzip\r\n\r\n", data]
        self.assertTrue(sources.acquire(self.store, self.filters, "tooling", WHEEL, sha))
        self.assertEqual(self.store.read(sha), data)

    def test_scoped_registry_paths_are_literal_but_authority_cannot_have_userinfo(self):
        host = "registry.npmjs.org"
        url = f"https://{host}/@scope/pkg/-/pkg-1.tgz"
        self.curl.side_effect = [
            [b"HTTP/2 302 \r\nLocation: /@other/pkg/-/pkg-1.tgz\r\n\r\n"],
            [b"HTTP/2 200 \r\nContent-Type: application/octet-stream\r\n\r\nabc"],
        ]
        sha = hashlib.sha256(b"abc").hexdigest()
        self.assertEqual(sources.destination(url, self.filters.tooling, sources.TOOLING), host)
        self.store.put(sha, sources._chunks(
            url, host, 3, sources.DISTRIBUTIONS, origins=self.filters.tooling,
        ))
        self.assertEqual(
            [call.args[0][-1] for call in self.curl.call_args_list],
            [url, url.replace("@scope", "@other")],
        )
        self.dns.reset_mock()
        for user in ("user@", "user:pass@", "user%40", "@"):
            with self.subTest(user=user), self.assertRaises(ValueError):
                sources.acquire(self.store, self.filters, "tooling", url.replace(host, user + host), sha)
        self.dns.assert_not_called()

    def test_redirects_recheck_each_origin_and_budget_without_forwarding_headers(self):
        history = []
        self.curl.side_effect = [
            [b"HTTP/2 307 \r\nLocation: https://nodejs.org/file\r\nSet-Cookie: abc\r\n\r\nx"],
            [b"HTTP/1.1 200 OK\r\ncontent-type: application/x-xz\r\n\r\nabc"],
        ]
        with patch("smat.sources.time.monotonic", side_effect=[10, 11, 16]):
            content = b"".join(sources._chunks(
                WHEEL, "files.pythonhosted.org", 4, sources.DISTRIBUTIONS,
                origins=self.filters.tooling, redirects=history,
            ))
        self.assertEqual(content, b"abc")
        self.assertEqual(history, [dict(status=307, host="nodejs.org")])
        cmd, _, seconds = self.curl.call_args.args
        self.assertEqual(seconds, sources.BINARY_SECONDS - 6)
        self.assertEqual(cmd[cmd.index("--max-filesize") + 1], "3")
        self.assertIn("nodejs.org:443:93.184.216.34", cmd)
        self.assertNotIn("abc", str(cmd))
        self.assertNotIn("-L", cmd)
        self.assertEqual(self.dns.call_count, 2)

    def test_reject_bad_hops_before_contact_or_publication(self):
        def redirect(target):
            return [b"HTTP/2 302 \r\nLocation: " + target + b"\r\n\r\n"]

        def reject(reason):
            stream = sources._chunks(
                WHEEL, "files.pythonhosted.org", 10, sources.DISTRIBUTIONS,
                origins=Origins(policy="recommended", deny=["nodejs.org"]),
            )
            with self.assertRaisesRegex(sources.TransferError, reason) as err:
                self.store.put("0" * 64, stream)
            self.assertNotIn("secret", str(err.exception))
            self.assertFalse(list(self.store.path.iterdir()))

        for target, reason in (
            (b"https://nodejs.org/secret", "policy"), (b"https://unknown.example.org/", "policy"),
            (b"http://pypi.org/", "invalid"), (b"https://u@pypi.org/", "invalid"),
            (b"/file?sig=secret", "invalid"), (WHEEL.encode(), "loop"),
            (b"/x\r\nlocation: /y", "Ambiguous"),
        ):
            self.dns.reset_mock()
            self.curl.return_value = redirect(target)
            reject(reason)
            self.dns.assert_called_once()
        self.curl.side_effect = [redirect(t) for t in (b"/1", b"/2", b"/3", b"/4")]
        reject("hop")
        self.curl.side_effect = [redirect(b"/next")]
        self.dns.side_effect = [self.dns.return_value, [(0, 0, 0, 0, ("127.0.0.1", 443))]]
        reject("not public")

    def test_pypi_binary_type_only_for_pinned_distributions(self):
        body = b"example"
        sha = hashlib.sha256(body).hexdigest()
        self.curl.return_value = [b"HTTP/2 200 \r\nContent-Type: binary/octet-stream\r\n\r\n" + body]
        with self.assertRaises(ValueError):
            sources.web(WHEEL)
        with self.assertRaises(ValueError):
            sources._get(WHEEL, "files.pythonhosted.org", 100, (b"application/json",))
        with self.assertRaises(ValueError):
            sources.acquire(self.store, self.filters, "tooling", WHEEL, "0" * 64)
        self.assertFalse(list(self.store.path.iterdir()))
        self.assertTrue(sources.acquire(self.store, self.filters, "tooling", WHEEL, sha))
        self.assertEqual(self.store.read(sha), body)

    def test_tooling_and_resources_are_separate_from_lookup_and_each_other(self):
        body = b"\xff\x00" * 40000
        digest = hashlib.sha256(body).hexdigest()
        for kind, url in (("tooling", SCHEMA), ("resources", WHEEL)):
            with self.assertRaises(OriginDenied):
                sources.acquire(self.store, self.filters, kind, url, digest)
        self.dns.assert_not_called()
        self.curl.return_value = [b"HTTP/2 200 \r\nContent-Type: application/octet-stream\r\n\r\n" + body]
        self.assertTrue(
            sources.acquire(self.store, self.filters, "tooling", WHEEL, digest)
        )
        self.assertEqual(self.store.read(digest), body)
        self.assertFalse(
            sources.acquire(self.store, self.filters, "tooling", WHEEL, digest)
        )
        denied = Acquisition(tooling=Origins(policy="offline"))
        with self.assertRaises(OriginDenied):
            sources.acquire(self.store, denied, "tooling", WHEEL, digest)
        self.dns.assert_called_once()
        self.curl.assert_called_once()
        schema = b" " * 70000 + b"{}"
        self.curl.return_value = [b"HTTP/2 200 \r\nContent-Type: application/json\r\n\r\n" + schema]
        sources.acquire(
            self.store, self.filters, "resources", SCHEMA, hashlib.sha256(schema).hexdigest()
        )
        with self.assertRaises(ValueError):
            sources.web(SCHEMA)

    def test_allowlisted_transport_still_rejects_private_addresses_and_bad_files(self):
        def attempt():
            with self.assertRaises(ValueError):
                sources.acquire(self.store, self.filters, "tooling", WHEEL, "0" * 64)
            self.assertFalse(list(self.store.path.iterdir()))

        self.dns.return_value.append((None, None, None, None, ("10.0.0.1", 443)))
        attempt()
        self.curl.assert_not_called()
        self.dns.return_value.pop()
        for response in (
            b"HTTP/2 302 \r\nContent-Type: application/octet-stream\r\n\r\nx", b"HTTP/2 200 \r\nContent-Type: text/html\r\n\r\nx",
            b"HTTP/2 200 \r\nContent-Type: application/octet-stream\r\n\r\n" + b"x" * 100001,
            b"HTTP/2 200 \r\nContent-Type: application/octet-stream\r\n\r\nwrong hash",
        ):
            self.curl.return_value = [response]
            attempt()
