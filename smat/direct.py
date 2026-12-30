"""Deployment metadata and closed provider profiles for direct Copilot sessions."""

import re
from dataclasses import dataclass
from typing import Annotated, Literal, get_args

from pydantic import Field, TypeAdapter, ValidationError

from .gateway import MODEL, OUTPUT_LIMIT, PROMPT_LIMIT

VERSION = "1.0.129"
PREFIX = f"process:copilot:{VERSION}:smat-only:"
LOGIN = "copilot-login"
ModelID = Annotated[str, Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9._-]{0,63}$")]
MODEL_ID = TypeAdapter(ModelID)
Effort = Literal["none", "minimal", "low", "medium", "high", "xhigh", "max"]
EFFORTS = get_args(Effort)


def is_process(runtime):
    return runtime.startswith("process:")


@dataclass(frozen=True)
class Profile:
    image: str
    provider: str
    model: str = MODEL
    effort: Effort | None = None

    def __post_init__(self):
        if not re.fullmatch(r"sha256:[a-f0-9]{64}", self.image):
            raise ValueError(
                "Supply the immutable application image ID in SMAT_IMAGE_ID"
            )
        if self.effort is not None and (
            self.provider != LOGIN or self.effort not in EFFORTS
        ):
            raise ValueError("Expected a supported Copilot reasoning effort")
        if self.provider == LOGIN:
            try:
                MODEL_ID.validate_python(self.model)
            except ValidationError:
                raise ValueError("Invalid Copilot model ID") from None
            if self.model.lower() in ("auto", MODEL):
                raise ValueError(
                    "Select an explicit live Copilot model, not auto or the fixture model"
                )
        elif self.model != MODEL or self.provider not in {
            "scripted",
            "scripted-team",
            "scripted-decision",
            "scripted-retirement",
            "scripted-wait",
            "scripted-process",
        }:
            raise ValueError("Unsupported direct provider or model")

    @property
    def name(self):
        return (
            PREFIX
            + ("login" if self.provider == LOGIN else "offline")
            + (":" + self.effort if self.effort else "")
            + "@"
            + self.image
        )

    def model_args(self):
        if self.provider != LOGIN:
            return []
        args = ["--model", self.model]
        if self.effort:
            args.extend(["--reasoning-effort", self.effort])
        return args

    def environment(self, port=None):
        if self.provider == LOGIN:
            if port is not None:
                raise ValueError("Unexpected model endpoint")
            env = {"COPILOT_MODEL": self.model}
            if self.effort:
                env["SMAT_EXPECTED_EFFORT"] = self.effort
            return env
        if not port:
            raise ValueError("Missing scripted fixture")
        return {
            "COPILOT_OFFLINE": "true",
            "COPILOT_PROVIDER_TYPE": "openai",
            "COPILOT_PROVIDER_WIRE_API": "completions",
            "COPILOT_PROVIDER_BASE_URL": f"http://127.0.0.1:{port}/v1",
            "COPILOT_MODEL": self.model,
            "COPILOT_PROVIDER_MAX_PROMPT_TOKENS": str(PROMPT_LIMIT),
            "COPILOT_PROVIDER_MAX_OUTPUT_TOKENS": str(OUTPUT_LIMIT),
        }


class CopilotLogin:
    """Marker only. Copilot CLI, not SMAT, owns this inference route."""

    mode = LOGIN
