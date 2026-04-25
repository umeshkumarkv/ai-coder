from __future__ import annotations

from dataclasses import dataclass

from src.config import Config
from src.models.claude_client import ClaudeClient
from src.models.ollama_client import OllamaClient
from src.router.classifier import TaskAnalysis


@dataclass
class RoutingDecision:
    model_name: str
    tier: str          # "fast" | "balanced" | "powerful" | "cloud"
    reason: str


class Router:
    def __init__(self, config: Config):
        self._config = config
        self._ollama: OllamaClient | None | bool = None   # None=unchecked, False=unavailable
        self._claude: ClaudeClient | None | bool = None

    # ── public ────────────────────────────────────────────────────────────────

    def decide(self, analysis: TaskAnalysis) -> RoutingDecision:
        score = analysis.complexity

        if score >= self._config.cloud_threshold:
            if self._cloud_ok():
                return RoutingDecision(
                    self._config.cloud_model, "cloud",
                    f"score {score} ≥ {self._config.cloud_threshold} → Claude"
                )
            # Fall through to best available local
            return RoutingDecision(
                self._best_local(),
                "powerful",
                f"score {score} ≥ {self._config.cloud_threshold} but Claude unavailable → best local",
            )

        if score >= self._config.powerful_threshold:
            return RoutingDecision(
                self._pick_local(self._config.powerful_model, self._config.balanced_model),
                "powerful",
                f"score {score} → powerful local",
            )

        if score >= self._config.balanced_threshold:
            return RoutingDecision(
                self._pick_local(self._config.balanced_model, self._config.fast_model),
                "balanced",
                f"score {score} → balanced local",
            )

        return RoutingDecision(
            self._pick_local(self._config.fast_model, self._config.balanced_model),
            "fast",
            f"score {score} → fast local",
        )

    def get_client(self, tier: str) -> OllamaClient | ClaudeClient:
        if tier == "cloud":
            client = self._get_claude()
            if client:
                return client
        ollama = self._get_ollama()
        if ollama:
            return ollama
        raise RuntimeError(
            "No model backend available.\n"
            "  • Make sure Ollama is running: `ollama serve`\n"
            "  • Or set ANTHROPIC_API_KEY in .env for Claude fallback."
        )

    def available_local_models(self) -> list[str]:
        ollama = self._get_ollama()
        return ollama.list_models() if ollama else []

    def cloud_available(self) -> bool:
        return self._cloud_ok()

    # ── internals ─────────────────────────────────────────────────────────────

    def _get_ollama(self) -> OllamaClient | None:
        if self._ollama is None:
            client = OllamaClient(self._config.ollama_host)
            self._ollama = client if client.is_available() else False
        return self._ollama if self._ollama else None

    def _get_claude(self) -> ClaudeClient | None:
        if self._claude is None:
            client = ClaudeClient(self._config.claude_api_key)
            self._claude = client if client.is_available() else False
        return self._claude if self._claude else None

    def _cloud_ok(self) -> bool:
        return self._get_claude() is not None

    def _pick_local(self, preferred: str, fallback: str) -> str:
        ollama = self._get_ollama()
        if ollama is None:
            return preferred
        if ollama.model_exists(preferred):
            return preferred
        if ollama.model_exists(fallback):
            return fallback
        return preferred  # will trigger auto-pull in agent

    def _best_local(self) -> str:
        for model in (
            self._config.powerful_model,
            self._config.balanced_model,
            self._config.fast_model,
        ):
            if self._pick_local(model, model) == model:
                ollama = self._get_ollama()
                if ollama and ollama.model_exists(model):
                    return model
        return self._config.balanced_model
