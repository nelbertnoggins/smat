"""Operator destination filters, never grants to fetch, install or execute."""

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

# Exact hosts, not patterns or trust in their contents. Review with the image.
TOOLING = frozenset(
    {
        "pypi.org",
        "files.pythonhosted.org",
        "registry.npmjs.org",
        "nodejs.org",
        "cdn.playwright.dev",
        "playwright.download.prss.microsoft.com",
        "go.dev",
        "dl.google.com",
        "proxy.golang.org",
        "sum.golang.org",
        "crates.io",
        "index.crates.io",
        "static.crates.io",
        "static.rust-lang.org",
        "repo.maven.apache.org",
        "api.nuget.org",
    }
)
DOCUMENTS = frozenset(
    {"docs.python.org", "docs.github.com", "go.dev", "packaging.python.org"}
)
RESOURCES = frozenset({"www.schemastore.org", "json.schemastore.org"})


class OriginDenied(ValueError):
    """Policy refusal before name resolution. Don't echo peer input."""

    def __init__(self, host):
        super().__init__("Destination blocked by operator policy; do not retry")
        self.host = host


def hostname(value: str) -> str:
    if (
        not isinstance(value, str)
        or len(value) > 253
        or not re.fullmatch(
            r"(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,63}",
            value,
        )
    ):
        raise ValueError("Expected an exact public DNS name")
    return value.lower()


class Origins(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)

    policy: Literal["offline", "recommended", "extended", "custom", "public"]
    allow: tuple[str, ...] = Field((), max_length=64)
    deny: tuple[str, ...] = Field((), max_length=64)

    @field_validator("allow", "deny", mode="before")
    @classmethod
    def names(cls, names):
        if not isinstance(names, (list, tuple)) or len(names) > 64:
            raise ValueError("Expected a list of up to 64 hosts")
        return tuple(sorted({hostname(name) for name in names}))

    @model_validator(mode="after")
    def check(self):
        if bool(self.allow) != (self.policy in ("extended", "custom")):
            raise ValueError("Use a nonempty allow list only with extended or custom")
        if self.policy == "offline" and self.deny:
            raise ValueError("Offline policy takes no hosts")
        return self

    def permitted(self, recommended):
        if self.policy == "public":
            return None  # Any screened public host except explicit denials.
        hosts = set(self.allow)
        if self.policy in ("recommended", "extended"):
            hosts.update(recommended)
        return sorted(hosts.difference(self.deny))

    def require(self, host, recommended):
        hosts = self.permitted(recommended)
        if host in self.deny or (hosts is not None and host not in hosts):
            raise OriginDenied(host)


class Acquisition(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)

    # Preserve the existing opt-in --network public document permission.
    # Tooling has separate grants. Resource downloads are not enabled.
    documents: Origins = Origins(policy="public")
    tooling: Origins = Origins(policy="recommended")
    resources: Origins = Origins(policy="recommended")

    def destinations(self):
        return {
            "documents": self.documents.permitted(DOCUMENTS),
            "tooling": self.tooling.permitted(TOOLING),
            "resources": self.resources.permitted(RESOURCES),
        }


class Tooling(BaseModel):
    """Independent opt-ins, not implied by lookup, execution or origin filters."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    acquire: bool = False
    install: bool = False
    reuse: bool = False

    def check(self, isolated, filters):
        if self.acquire and filters.tooling.policy == "offline":
            raise ValueError("Tool acquisition needs a non-offline tooling filter")
        if (self.install or self.reuse) and not isolated:
            raise ValueError("Tool installation and reuse require isolated execution")

    def describe(self):
        if not any(self.model_dump().values()):
            return "tooling: disabled"
        return (
            f"tooling: {self.model_dump_json()} (acquire permits outbound HTTPS); "
            "512 MiB/download or install set, 2 GiB/run acquisition reservations, 4 GiB/task, "
            "1 GiB/65536 files installed, 3 GiB RAM per environment job, 2 active/128 total jobs"
        )
