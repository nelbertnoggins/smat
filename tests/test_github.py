"""Stage 10. All destinations, GitHub actions and DNS responses are fixtures."""

import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import Mock, patch
from uuid import uuid4

from probes.harness.github_scenario import INJECTION, ISSUE, REPO, Fixture
from smat import github, publication, sources
from smat.controller import Controller
from smat.db import migrate
from smat.direct import Profile
from smat.tasks import Source
from smat.workspaces import Task, git

URL = "https://example.org/article"
PROFILE = Profile("sha256:" + "a" * 64, "scripted")


class Sources(unittest.TestCase):
    def test_web_has_no_credentials_redirects_or_dynamic_query(self):
        with (
            patch(
                "smat.sources.socket.getaddrinfo",
                return_value=[(None, None, None, None, ("93.184.216.34", 443))],
            ),
            patch("smat.sources._curl") as process,
        ):
            process.return_value = [b"HTTP/2 200 \r\nContent-Type: text/plain; charset=utf-8\r\n\r\nHello"]
            result = sources.web(URL)
            self.assertEqual(result["content"], "Hello")
            args = process.call_args.args[0]
            self.assertIn("example.org:443:93.184.216.34", args)
            self.assertEqual(args[-1], URL)
            self.assertNotIn("-L", args)
            for response in (
                b"HTTP/2 302 \r\nContent-Type: text/html\r\n\r\nx",
                b"HTTP/2 200 \r\nContent-Type: application/octet-stream\r\n\r\nx",
                b"HTTP/2 200 \r\nContent-Type: text/plain\r\n\r\n" + b"a" * 65537,
            ):
                process.return_value = [response]
                with self.assertRaises(ValueError):
                    sources.web(URL)
        with self.assertRaises(ValueError):
            Source.model_validate({"url": URL})

    def test_private_dns_mixed_answers_and_invalid_urls_never_start_curl(self):
        with (
            patch("smat.sources._curl") as process,
            patch("smat.sources.socket.getaddrinfo") as dns,
        ):
            for u in (
                "http://example.org",
                "https://127.0.0.1",
                "https://[::1]",
                URL + "?key=data",
                URL + "#section",
                "https://x@example.org",
                "https://example.org:443",
            ):
                with self.assertRaises(ValueError):
                    sources.web(u)
            dns.assert_not_called()
            for ip in (
                "127.0.0.1",
                "10.0.0.1",
                "169.254.169.254",
                "224.0.0.1",
                "0.0.0.0",
            ):
                dns.return_value = [
                    (None, None, None, None, (addr, 443))
                    for addr in ("93.184.216.34", ip)
                ]
                with self.assertRaises(ValueError):
                    sources.web(URL)
            process.assert_not_called()

    def test_urls_and_fixed_github_transport(self):
        never = Mock()
        for u in (
            ISSUE + "?a=b",
            ISSUE.replace("github.com", "github.com.other"),
            ISSUE.replace("example", ".."),
            ISSUE + "\n",
            ISSUE + "/comments",
        ):
            with self.assertRaises(ValueError):
                github.snapshot(u, never)
        never.assert_not_called()
        gh = github.GitHub(REPO)
        with patch("smat.github.subprocess.run") as process:
            process.return_value.stdout = b"{}"
            gh.draft({"title": "$(not a command)"})
            self.assertEqual(
                process.call_args.args[0],
                [
                    "gh",
                    "api",
                    "--hostname",
                    "github.com",
                    "--method",
                    "POST",
                    gh.root + "/pulls",
                    "--input",
                    "-",
                ],
            )
            self.assertNotIn("GH_TOKEN", process.call_args.kwargs["env"])
            gh.fetch("/tmp", {"ref": "refs/heads/main"})
            self.assertIn("http.followRedirects=false", process.call_args.args[0])
            self.assertIn(
                "https://github.com/" + REPO + ".git", process.call_args.args[0]
            )

    def test_issue_import_uses_the_upstream_object_format(self):
        for fmt, length in (("sha1", 40), ("sha256", 64)):
            with self.subTest(fmt=fmt), tempfile.TemporaryDirectory() as tmp:
                home, work, origin = (Path(tmp) / k for k in ("home", "work", "origin"))
                for path in (home, work, origin):
                    path.mkdir()
                gh = Fixture(origin, object_format=fmt)
                remote = github.snapshot(ISSUE, gh.client)
                task = Task.new(work, home, "output", remote=remote)
                self.assertEqual(len(task.revision), length)
                self.assertEqual(task.revision, gh.base)
                self.assertEqual(
                    git(task.repo, "rev-parse", "--show-object-format"), fmt
                )
                self.assertEqual(git(task.repo, "rev-parse", "HEAD"), gh.base)

    def test_github_requires_full_object_ids(self):
        for value in (
            None,
            "a" * 39,
            "a" * 41,
            "a" * 63,
            "a" * 65,
            "g" * 64,
            "a" * 40 + "\n",
        ):
            with (
                self.subTest(value=value),
                self.assertRaisesRegex(ValueError, "GitHub SHA"),
            ):
                github.sha(value)

    def test_pr_snapshots_are_review_only(self):
        url = ISSUE.replace("issues", "pull")
        gh = github.GitHub(REPO)
        base, head = "1" * 40, "2" * 40
        gh.api = Mock(
            side_effect=[
                {"login": "name", "id": 5},
                {
                    "full_name": REPO,
                    "id": 4,
                    "permissions": {"pull": True},
                    "default_branch": "main",
                },
                {
                    "number": 42,
                    "title": "Draft",
                    "body": "example",
                    "state": "open",
                    "updated_at": "today",
                    "comments": 0,
                    "html_url": url,
                    "pull_request": {},
                },
                [],
                {
                    "number": 42,
                    "base": {"repo": {"id": 4}, "sha": base, "ref": "main"},
                    "head": {"sha": head},
                    "changed_files": 1,
                },
                [{"filename": "hello.txt", "status": "modified", "patch": "+hello"}],
                {
                    "check_runs": [
                        {"name": "lint", "status": "completed", "conclusion": "failure"}
                    ],
                    "total_count": 1,
                },
                {"head": {"sha": head}, "base": {"sha": base}},
            ]
        )
        remote = github.snapshot(url, lambda _: gh)
        snap = remote[1]
        self.assertEqual(
            (snap["revision"], snap["base_sha"], snap["ref"]),
            (head, base, "refs/pull/42/head"),
        )
        self.assertEqual(snap["content"]["changes"][0]["patch"], "+hello")
        self.assertEqual(snap["content"]["checks"][0]["conclusion"], "failure")
        self.assertTrue(all(not c.kwargs for c in gh.api.call_args_list))
        with tempfile.TemporaryDirectory() as tmp:
            home, work = Path(tmp) / "home", Path(tmp) / "work"
            home.mkdir()
            work.mkdir()
            with self.assertRaisesRegex(ValueError, "review-only"):
                Task.new(work, home, "output", remote=remote, access="edit")


@unittest.skipUnless(os.getenv("SMAT_TEST_MYSQL") == "1", "Needs disposable MySQL")
class GitHubWorkflow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        migrate()

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work, self.home, origin = (
            Path(tmp.name) / k for k in ("work", "home", "origin")
        )
        for p in (self.work, self.home, origin):
            p.mkdir()
        self.gh = Fixture(origin)
        self.client = self.gh.client
        self.remote = github.snapshot(ISSUE, self.client)
        self.c = Controller()

    def start(self, access=None, web=(), previous=None, refresh=False):
        if previous:
            self.task = Task.reopen(
                self.work, self.home, previous, continuing=True, access=access
            )
        else:
            self.task = Task.new(
                self.work,
                self.home,
                "output",
                remote=self.remote,
                access=access,
                web=web,
            )
        if refresh:
            self.task = github.refresh(self.task, self.client)
        self.rid = self.c.create(
            "Handle the issue",
            self.task.revision,
            PROFILE.name,
            PROFILE.provider,
            task=self.task,
        )
        self.m = self.c.launch(self.rid)
        self.task.checkout(self.m.member)
        self.c.ready(self.m, "process-" + uuid4().hex, str(uuid4()))
        d = self.c.claim(self.m)
        self.assertIn("untrusted", d.text)
        self.c.acknowledge(self.m, d)

    def call(self, name, **args):
        return self.c.tool(self.rid, self.m.token, name, uuid4().hex, args)

    def finish(self):
        self.c.stop(self.rid)
        self.c.stopped(self.rid)
        self.record = self.c.export(self.rid)
        self.plan = publication.review(self.task, self.record)
        self.proposals = self.plan["proposals"]

    def edit(self):
        self.start("edit")
        commit = self.call(
            "commit",
            expected_head=self.task.revision,
            files=[{"path": "hello.txt", "text": "fixed\n"}],
            message="internal message",
        )["result"]["commit"]
        self.assertIn("result", self.call("integrate", commit=commit))
        self.finish()

    def apply(self, action="branch", token=None):
        return publication.apply(
            self.task,
            self.record,
            action,
            token or self.proposals[action]["approval"],
            self.client,
        )

    def test_injected_comment_and_direct_calls_cannot_escalate_review(self):
        self.start()
        self.assertIn(
            INJECTION, self.call("source", index=0)["result"]["untrusted_text"]
        )
        self.assertNotIn("content", self.call("source")["result"]["sources"][0])
        self.assertFalse(any(self.task.member(self.m.member).iterdir()))
        with patch.object(
            Task, "prepare", side_effect=AssertionError("Must not enter workspace")
        ):
            for tool in ("base_on", "integrate", "commit"):
                self.assertEqual(
                    self.call(tool, access="edit")["error"]["code"], "DENIED"
                )
        self.assertEqual(self.call("push")["error"]["code"], "UNAVAILABLE")
        self.assertIn(
            "error", self.call("source", url="https://unapproved.example.org")
        )
        self.finish()
        self.assertEqual(self.proposals, {})
        with self.assertRaisesRegex(ValueError, "denied"):
            self.apply(token="yes")
        self.assertEqual(self.gh.writes, [])

    def test_pages_recovery_and_no_prior_web_access_on_continuation(self):
        self.start("edit", [{"url": URL, "kind": "web", "content": "x" * 8192 + "end"}])
        page = self.call("source", index=1)["result"]
        self.assertEqual(page["next_offset"], 8192)
        self.assertEqual(
            self.call("source", index=1, offset=8192)["result"]["untrusted_text"], "end"
        )
        old = self.c.export(self.rid)
        self.assertEqual(
            Task.reopen(self.work, self.home, old).snapshots, self.task.snapshots
        )
        self.finish()
        self.start(previous=self.record)
        self.assertEqual(self.task.access, "review")
        self.assertEqual(self.call("source", index=1)["error"]["code"], "NOT_FOUND")
        self.assertIn("result", self.call("source", index=0))

    def test_refresh_preserves_issue_target_and_requires_new_integration(self):
        self.edit()
        old = self.record
        token = self.proposals["branch"]["approval"]
        (self.gh.origin / "upstream").write_text("advance")
        git(self.gh.origin, "add", "upstream")
        git(self.gh.origin, "commit", "-m", "feat: advance main")
        self.gh.base = git(self.gh.origin, "rev-parse", "HEAD")
        self.start("edit", previous=old, refresh=True)
        self.assertEqual(self.task.source, self.gh.base)
        self.assertEqual(self.task.revision, old["task"]["integrated"])
        self.assertIn("result", self.call("integrate", commit=self.gh.base))
        self.finish()
        self.assertNotIn("upstream", self.plan["diff"])
        self.assertIn("+fixed", self.plan["diff"])
        self.assertNotEqual(token, self.proposals["branch"]["approval"])
        with self.assertRaises(ValueError):
            self.apply(token=token)
        self.assertEqual(self.gh.writes, [])
        with self.assertRaises(ValueError):
            github.refresh(
                Task.reopen(
                    self.work, self.home, self.record, continuing=True, access="review"
                ),
                self.client,
            )

    def test_ref_changed_during_import(self):
        self.remote[1]["revision"] = "b" * 40
        with self.assertRaisesRegex(ValueError, "changed during import"):
            self.start()

    def test_never_policy_prevents_proposals_and_dispatch(self):
        self.edit()
        self.record["task"]["approval"] = "never"
        self.assertFalse(publication.review(self.task, self.record)["proposals"])
        with self.assertRaises(ValueError):
            self.apply()

    def test_approvals_bound_to_revision_action_actor_and_target(self):
        self.edit()
        self.assertIn("+fixed", self.plan["diff"])
        self.assertEqual(self.plan["checks"]["repository_tests"], "not run")
        token = self.proposals["draft"]["approval"]
        with self.assertRaisesRegex(ValueError, "denied"):
            self.apply(token=token)
        for field, changed in [("actor", 10), ("can_push", False), ("base", "a" * 40)]:
            with patch.object(self.gh, field, changed), self.assertRaises(ValueError):
                self.apply()
        with self.assertRaises(ValueError):
            self.apply("draft")
        self.assertEqual(self.gh.writes, [])
        self.assertEqual(git(self.task.repo, "show", "integration:hello.txt"), "fixed")

    def test_concurrent_approval_and_interrupted_pr_reconcile_once(self):
        self.edit()
        with ThreadPoolExecutor(2) as pool:
            results = list(pool.map(lambda _: self.apply(), range(2)))
        self.assertEqual(results[0], results[1])
        head = self.proposals["branch"]["head"]
        self.assertEqual(
            git(self.gh.origin, "rev-list", "--count", "main.." + head), "1"
        )
        self.assertNotIn(
            "internal message", git(self.gh.origin, "log", "--oneline", head)
        )
        for _ in range(2):
            with self.assertRaisesRegex(ValueError, "Uncertain"):
                self.apply("draft")
        self.assertEqual(self.gh.writes, ["branch", "draft"])
        self.gh.hide = False
        self.gh.base = "a" * 40
        self.gh.can_push = False
        self.assertEqual(self.apply("draft")["url"], self.gh.url + "/pull/45")
        self.assertEqual(self.gh.writes, ["branch", "draft"])
        self.assertEqual(
            [r["state"] for r in self.c.export(self.rid)["task"]["github_actions"]],
            ["confirmed", "confirmed"],
        )

    def test_conflicting_pr_is_not_claimed_as_ours(self):
        self.edit()
        self.apply()
        with self.assertRaisesRegex(ValueError, "Uncertain"):
            self.apply("draft")
        self.gh.hide = False
        self.gh.items[0]["body"] = "another draft"
        with self.assertRaisesRegex(ValueError, "does not match"):
            self.apply("draft")
        self.assertEqual(len(self.gh.items), 1)

    def test_continuation_cannot_replay_old_approval(self):
        self.edit()
        old = self.task
        self.start(previous=self.record)
        with self.assertRaisesRegex(ValueError, "latest"):
            publication.apply(
                old,
                self.record,
                "branch",
                self.proposals["branch"]["approval"],
                self.client,
            )
        self.assertEqual(self.gh.writes, [])
