"""Fixed github.com operations. Invoked only by the operator, never over MCP."""

import json
import re
import subprocess
import time
from urllib.parse import quote

from .git import GIT_ENV, OBJECT_ID

ENV = GIT_ENV | {
    "PATH": "/usr/local/bin:/usr/bin:/bin",
    "HOME": "/smat-home",
    "GH_CONFIG_DIR": "/smat-home/.config/gh",
    "GH_NO_UPDATE_NOTIFIER": "1",
    "GH_PROMPT_DISABLED": "1",
    "GIT_ALLOW_PROTOCOL": "https",
}
PROJECT = r"[a-zA-Z0-9][a-zA-Z0-9-]{0,38}/[a-zA-Z0-9_][a-zA-Z0-9._-]{0,99}"


def branch(value):
    if (
        not re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_./-]{0,199}", value)
        or ".." in value
        or "//" in value
        or value.endswith(("/", "."))
    ):
        raise ValueError("Unsupported branch name")
    return value


def sha(value):
    if not isinstance(value, str) or not re.fullmatch(OBJECT_ID, value):
        raise ValueError("Unexpected GitHub SHA")
    return value


class GitHub:
    def __init__(self, repo):
        if not re.fullmatch(PROJECT, repo) or repo.lower().endswith(".git"):
            raise ValueError("Expected canonical GitHub owner/repository")
        self.repo = repo
        self.root = "repos/" + repo

    def api(self, path, *, post=None):
        args = [
            "gh",
            "api",
            "--hostname",
            "github.com",
            "--method",
            "GET" if post is None else "POST",
            path,
        ]
        if post is not None:
            args += ["--input", "-"]
        try:
            out = subprocess.run(
                args,
                input=json.dumps(post).encode() if post is not None else b"",
                env=ENV,
                cwd="/",
                capture_output=True,
                check=True,
                timeout=300,
            )
            return json.loads(out.stdout)
        except (OSError, subprocess.SubprocessError, ValueError) as exc:
            raise ValueError(
                "GitHub request failed; check gh login, repository access and network"
            ) from exc

    def transfer(self, repo, *args):
        try:
            subprocess.run(
                [
                    "git",
                    "-C",
                    repo,
                    "-c",
                    "core.hooksPath=/dev/null",
                    "-c",
                    "credential.helper=!gh auth git-credential",
                    "-c",
                    "http.followRedirects=false",
                    "-c",
                    "fetch.fsckObjects=true",
                    *args,
                ],
                env=ENV,
                capture_output=True,
                check=True,
                timeout=300,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            raise ValueError(
                "GitHub transfer failed; check Git access and revision"
            ) from exc

    @property
    def url(self):
        return "https://github.com/" + self.repo

    def fetch(self, repo, snapshot):
        self.transfer(
            repo,
            "fetch",
            "--no-tags",
            "--no-recurse-submodules",
            "--depth=1",
            self.url + ".git",
            snapshot["ref"] + ":refs/heads/integration",
        )

    def push(self, repo, head, commit):
        # Empty expectation means CREATE ONLY, even if the ref appears mid-flight.
        ref = "refs/heads/" + branch(head)
        self.transfer(
            repo,
            "push",
            "--no-follow-tags",
            "--recurse-submodules=no",
            "--force-with-lease=" + ref + ":",
            self.url + ".git",
            sha(commit) + ":" + ref,
        )

    def identity(self):
        user = self.api("user")
        project = self.api(self.root)
        if project["full_name"] != self.repo or not project.get("permissions", {}).get(
            "pull"
        ):
            raise ValueError("Use the canonical repository name with readable contents")
        return {
            "actor": user["login"],
            "actor_id": user["id"],
            "repository": self.repo,
            "repository_id": project["id"],
            "base": branch(project["default_branch"]),
            "can_push": project["permissions"].get("push") is True,
        }

    def tip(self, name):
        return sha(
            self.api(self.root + "/branches/" + quote(branch(name), safe=""))["commit"][
                "sha"
            ]
        )

    def lookup(self, head):
        # Empty arrays mean absent; a denied or failed request never does.
        ref = "refs/heads/" + branch(head)
        refs = self.api(self.root + "/git/matching-refs/heads/" + head)
        if not isinstance(refs, list) or any(not isinstance(r, dict) for r in refs):
            raise ValueError("Unable to verify branch")
        return next((sha(r["object"]["sha"]) for r in refs if r["ref"] == ref), None)

    def pulls(self, head):
        return self.api(
            self.root
            + "/pulls?state=all&per_page=100&head="
            + self.repo.split("/")[0]
            + ":"
            + branch(head)
        )

    def draft(self, proposal):
        self.api(self.root + "/pulls", post=proposal)


def snapshot(url, client=GitHub):
    match = re.fullmatch(
        rf"https://github\.com/({PROJECT})/(issues|pull)/([1-9][0-9]{{0,9}})", url
    )
    if not match:
        raise ValueError(
            "Expected a canonical https://github.com/OWNER/REPO/issues/N or /pull/N URL"
        )
    repo, kind, n = match.groups()
    gh = client(repo)
    info = gh.identity()
    item = gh.api(f"{gh.root}/issues/{n}")
    review = kind == "pull"
    if (
        item["html_url"] != url
        or ("pull_request" in item) != review
        or item["number"] != int(n)
    ):
        raise ValueError("Unexpected issue or pull request identity")
    comments = gh.api(f"{gh.root}/issues/{n}/comments?per_page=10")
    content = {k: item[k] for k in ("title", "body", "state", "updated_at")}
    content.update(
        comments=[c["body"] for c in comments],
        comments_truncated=item["comments"] > len(comments),
    )
    if review:
        pr = gh.api(f"{gh.root}/pulls/{n}")
        if pr["base"]["repo"]["id"] != info["repository_id"] or pr["number"] != int(n):
            raise ValueError("Unexpected pull request repository")
        info["base"] = branch(pr["base"]["ref"])
        base, revision = sha(pr["base"]["sha"]), sha(pr["head"]["sha"])
        ref = f"refs/pull/{n}/head"
        files = gh.api(f"{gh.root}/pulls/{n}/files?per_page=20")
        content["changes"] = [
            {k: f.get(k) for k in ("filename", "previous_filename", "status", "patch")}
            for f in files
        ]
        content["changes_truncated"] = pr["changed_files"] > len(files)
        checks = gh.api(f"{gh.root}/commits/{revision}/check-runs?per_page=30")
        content["checks"] = [
            {k: c[k] for k in ("name", "status", "conclusion")}
            for c in checks["check_runs"]
        ]
        content["checks_truncated"] = checks["total_count"] > len(content["checks"])
        latest = gh.api(f"{gh.root}/pulls/{n}")
        if latest["head"]["sha"] != revision or latest["base"]["sha"] != base:
            raise ValueError("Pull request moved during snapshot")
    else:
        ref = "refs/heads/" + info["base"]
        revision = base = gh.tip(info["base"])
    if len(json.dumps(content).encode()) > 131072:
        raise ValueError("GitHub discussion too large for a bounded snapshot")
    return gh, dict(
        info,
        kind="pull" if review else "issue",
        number=int(n),
        url=url,
        ref=ref,
        base_sha=base,
        revision=revision,
        content=content,
        fetched_at=int(time.time()),
    )


def refresh(task, client=GitHub):
    """Explicit new-run issue grant. Never move integration or a PR target."""
    from dataclasses import replace

    from .git import git

    if (
        not task.previous
        or task.kind != "github"
        or task.access != "edit"
        or task.snapshots[0]["kind"] != "issue"
    ):
        raise ValueError("Refresh only on an edit continuation of a GitHub issue")
    old = task.snapshots[0]
    gh, new = snapshot(old["url"], client)
    if any(
        new[key] != old[key]
        for key in ("repository_id", "repository", "actor_id", "base", "kind", "ref")
    ):
        raise ValueError("Changed identity, repository or branch")
    if new["revision"] != old["revision"]:
        with task.locked():
            gh.transfer(
                task.repo,
                "fetch",
                "--no-tags",
                "--no-recurse-submodules",
                "--depth=128",
                gh.url + ".git",
                new["ref"],
            )
            if git(task.repo, "rev-parse", "FETCH_HEAD") != new["revision"]:
                raise ValueError("Base moved during fetch")
            git(
                task.repo,
                "merge-base",
                "--is-ancestor",
                old["revision"],
                new["revision"],
            )
            git(
                task.repo,
                "update-ref",
                "refs/smat/bases/" + new["revision"],
                new["revision"],
            )
    return replace(task, source=new["revision"], snapshots=(new, *task.snapshots[1:]))
