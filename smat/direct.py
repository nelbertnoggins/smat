"""Deployment metadata and closed provider profiles for direct Copilot sessions."""

import re
from dataclasses import dataclass

from .gateway import MODEL, OUTPUT_LIMIT, PROMPT_LIMIT

VERSION = "1.0.129"
PREFIX = f"process:copilot:{VERSION}:smat-only:"
LOGIN = "copilot-login"
LIVE_MODELS = ("gpt-6-luna", "mai-code-2-flash")


def is_process(runtime):
    return runtime.startswith("process:")


@dataclass(frozen=True)
class Profile:
    image: str
    provider: str
    model: str = MODEL
    rate: str = ""

    def __post_init__(self):
        if not re.fullmatch(r"sha256:[a-f0-9]{64}", self.image):
            raise ValueError(
                "Supply the immutable application image ID in SMAT_IMAGE_ID"
            )
        if self.provider == LOGIN:
            if self.model not in LIVE_MODELS or not re.fullmatch(
                r"[0-9]{1,4}(?:\.[0-9]{1,4})?x", self.rate
            ):
                raise ValueError(
                    "Select an explicit supported model and confirm its Copilot rate (e.g. 0.5x)"
                )
        elif (
            self.model != MODEL
            or self.rate
            or self.provider
            not in {
                "scripted",
                "scripted-team",
                "scripted-decision",
                "scripted-retirement",
                "scripted-wait",
                "scripted-process",
            }
        ):
            raise ValueError("Unsupported direct provider or model")

    @property
    def name(self):
        return PREFIX + (self.rate or "offline") + "@" + self.image

    def environment(self, port=None):
        if self.provider == LOGIN:
            if port is not None:
                raise ValueError("Unexpected model endpoint")
            return {"COPILOT_MODEL": self.model}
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
