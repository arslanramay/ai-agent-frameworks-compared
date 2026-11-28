"""Model settings, read from the environment so the same code can talk to the fake server or a real model."""

import os
from dataclasses import dataclass
from pathlib import Path

DEFAULT_BASE_URL = "http://127.0.0.1:8101/v1"
DEFAULT_MODEL = "fake-research-model"


@dataclass(frozen=True)
class Settings:
    base_url: str
    api_key: str
    model: str
    max_steps: int


def settings() -> Settings:
    # Read on every call, not at import time, so tests can point the agents at a fake server on any port.
    return Settings(
        base_url=os.environ.get("LLM_BASE_URL", DEFAULT_BASE_URL),
        # OpenAI clients refuse to start without a key, even when the server ignores it.
        api_key=os.environ.get("LLM_API_KEY", "not-needed"),
        model=os.environ.get("LLM_MODEL", DEFAULT_MODEL),
        max_steps=int(os.environ.get("AGENT_MAX_STEPS", "8")),
    )


def load_instructions() -> str:
    return (Path(__file__).parent / "instructions.md").read_text(encoding="utf-8").strip()
