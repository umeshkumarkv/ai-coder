from __future__ import annotations

from src.models.base import SYSTEM_PROMPT


class ConversationManager:
    """
    Stores the conversation history in a format that works for both Ollama and
    Claude (the agent translates when needed).  Tool call / tool result messages
    are appended directly by the agent loop using the client-specific helpers.
    """

    def __init__(self, max_turns: int = 40):
        self._messages: list[dict] = []
        self._max_turns = max_turns
        self.system_prompt: str = SYSTEM_PROMPT
        self._claude_token_count: int = 0

    # ── public API ────────────────────────────────────────────────────────────

    def add_user(self, content: str) -> None:
        self._messages.append({"role": "user", "content": content})
        self._trim()

    def add_assistant(self, content: str) -> None:
        self._messages.append({"role": "assistant", "content": content})

    def append_raw(self, message: dict) -> None:
        """Append a pre-formatted message (tool call / tool result) directly."""
        self._messages.append(message)

    def get_messages(self, include_system: bool = True) -> list[dict]:
        if include_system:
            return [{"role": "system", "content": self.system_prompt}] + self._messages
        return list(self._messages)

    def clear(self) -> None:
        self._messages = []

    @property
    def turn_count(self) -> int:
        return sum(1 for m in self._messages if m["role"] == "user")

    def track_claude_tokens(self, tokens: int) -> None:
        self._claude_token_count += tokens

    @property
    def claude_tokens_used(self) -> int:
        return self._claude_token_count

    # ── private ───────────────────────────────────────────────────────────────

    def _trim(self) -> None:
        """Keep conversation within max_turns by dropping the oldest turns."""
        user_indices = [i for i, m in enumerate(self._messages) if m["role"] == "user"]
        if len(user_indices) > self._max_turns:
            cutoff = user_indices[len(user_indices) - self._max_turns]
            self._messages = self._messages[cutoff:]
