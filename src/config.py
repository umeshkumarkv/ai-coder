from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


@dataclass
class Config:
    # Local model tiers
    fast_model: str = "qwen2.5-coder:1.5b"
    balanced_model: str = "qwen2.5-coder:7b"
    powerful_model: str = "qwen2.5-coder:14b"

    # Cloud model (Claude) — used only when complexity is high AND API key present
    cloud_model: str = "claude-sonnet-4-6"

    # Complexity thresholds (0–10). A task scoring >= threshold uses that tier.
    cloud_threshold: int = 9
    powerful_threshold: int = 7
    balanced_threshold: int = 4
    # score < balanced_threshold → fast model

    # Ollama
    ollama_host: str = "http://localhost:11434"

    # Claude
    claude_api_key: str | None = None

    # Working directory shown to the agent
    working_dir: Path = field(default_factory=Path.cwd)

    @classmethod
    def from_env(cls) -> Config:
        return cls(
            fast_model=os.getenv("FAST_MODEL", "qwen2.5-coder:1.5b"),
            balanced_model=os.getenv("BALANCED_MODEL", "qwen2.5-coder:7b"),
            powerful_model=os.getenv("POWERFUL_MODEL", "qwen2.5-coder:14b"),
            cloud_model=os.getenv("CLOUD_MODEL", "claude-sonnet-4-6"),
            cloud_threshold=int(os.getenv("CLOUD_THRESHOLD", "9")),
            powerful_threshold=int(os.getenv("POWERFUL_THRESHOLD", "7")),
            balanced_threshold=int(os.getenv("BALANCED_THRESHOLD", "4")),
            ollama_host=os.getenv("OLLAMA_HOST", "http://localhost:11434"),
            claude_api_key=os.getenv("ANTHROPIC_API_KEY") or None,
            working_dir=Path.cwd(),
        )
