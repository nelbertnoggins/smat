"""Trusted launcher settings, never loaded from a task checkout or on recovery."""

import tomllib
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from .acquisition import Acquisition, Tooling
from .direct import LOGIN, Effort, ModelID

CONFIG = Path("/smat-home/config.toml")


class Defaults(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)

    provider: Literal["copilot-login", "scripted", "scripted-decision"] | None = None
    model: ModelID | None = None
    effort: Effort | None = None
    access: Literal["review", "edit"] = "review"
    approval: Literal["never", "manual"] = "never"
    layout: Literal["shared", "mine"] = "shared"
    execution: Literal["none", "isolated"] = "none"
    network: Literal["offline", "public"] = "offline"
    acquisition: Acquisition = Acquisition()
    tooling: Tooling = Tooling()
    seconds: int = Field(120, ge=1, le=3600)
    initial: int = Field(1, ge=1)
    concurrent: int = Field(2, ge=1)
    cumulative: int = Field(3, ge=1, le=100)

    @model_validator(mode="after")
    def check(self):
        self.tooling.check(self.execution == "isolated", self.acquisition)
        if not self.initial <= self.concurrent <= self.cumulative:
            raise ValueError("Require initial ≤ concurrent ≤ cumulative")
        if (self.model or self.effort) and self.provider not in (None, LOGIN):
            raise ValueError("Model and effort require copilot-login")
        return self

    @classmethod
    def load(cls):
        try:
            if CONFIG.is_symlink():
                raise ValueError("Use a regular file for /smat-home/config.toml")
            with CONFIG.open("rb") as f:
                return cls.model_validate(tomllib.load(f))
        except FileNotFoundError:
            return cls()
        except (OSError, tomllib.TOMLDecodeError, UnicodeError):
            raise ValueError("Cannot read /smat-home/config.toml as TOML") from None
        except ValidationError as exc:
            raise ValueError("Invalid /smat-home/config.toml: " + errors(exc)) from None

    def resolve(self, args):
        overrides = {
            k: v
            for k, v in vars(args).items()
            if k in type(self).model_fields and v is not None
        }
        if args.command == "chat":
            overrides["provider"] = LOGIN
        if overrides.get("provider", self.provider) != LOGIN:
            overrides.setdefault("model", None)
            overrides.setdefault("effort", None)
        try:
            result = type(self).model_validate(self.model_dump() | overrides)
        except ValidationError as exc:
            raise ValueError(errors(exc)) from None
        if not result.provider:
            raise ValueError(
                "Set provider in /smat-home/config.toml or pass --provider"
            )
        if result.provider == LOGIN and not result.model:
            raise ValueError(
                "Set a Copilot model in /smat-home/config.toml or pass --model"
            )
        return result


def errors(exc):
    return "; ".join(
        f"{'.'.join(map(str, e['loc'])) or 'settings'}: {e['msg']}"
        for e in exc.errors()
    )
