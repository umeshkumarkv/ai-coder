from __future__ import annotations

from typing import Any

from .base import StreamEvent, StreamGenerator, ToolCall


class ClaudeClient:
    def __init__(self, api_key: str | None = None):
        self._api_key = api_key
        self._client: Any = None

    # ── availability ──────────────────────────────────────────────────────────

    def is_available(self) -> bool:
        if not self._api_key:
            return False
        try:
            import anthropic  # noqa: F401
            return True
        except ImportError:
            return False

    def _get_client(self):
        if self._client is None:
            import anthropic
            self._client = anthropic.Anthropic(api_key=self._api_key)
        return self._client

    # ── chat ──────────────────────────────────────────────────────────────────

    def stream_with_tools(
        self,
        messages: list[dict],
        model: str,
        tools: list[dict] | None = None,
    ) -> StreamGenerator:
        """
        Stream a Claude completion.
        Yields StreamEvent(type="text") for each token.
        Yields StreamEvent(type="tool_calls") at the end if tool use is present.
        """
        client = self._get_client()

        # Separate system prompt
        system = ""
        filtered: list[dict] = []
        for m in messages:
            if m["role"] == "system":
                system = m["content"]
            else:
                filtered.append(m)

        kwargs: dict[str, Any] = {
            "model": model,
            "max_tokens": 8192,
            "messages": filtered,
        }
        if system:
            kwargs["system"] = system
        if tools:
            kwargs["tools"] = tools

        with client.messages.stream(**kwargs) as stream:
            for text in stream.text_stream:
                yield StreamEvent(type="text", content=text)

            final = stream.get_final_message()
            tool_uses = [
                ToolCall(id=block.id, name=block.name, args=block.input)
                for block in final.content
                if block.type == "tool_use"
            ]
            if tool_uses:
                yield StreamEvent(type="tool_calls", tool_calls=tool_uses)

    # ── message helpers ───────────────────────────────────────────────────────

    @staticmethod
    def make_tool_calls_message(text: str, tool_calls: list[ToolCall]) -> dict:
        """Claude's assistant message format when tool use was requested."""
        content: list[dict] = []
        if text:
            content.append({"type": "text", "text": text})
        for tc in tool_calls:
            content.append(
                {"type": "tool_use", "id": tc.id, "name": tc.name, "input": tc.args}
            )
        return {"role": "assistant", "content": content}

    @staticmethod
    def make_tool_result_message(tc: ToolCall, result: str) -> dict:
        """Claude's tool result is a user-role message."""
        return {
            "role": "user",
            "content": [
                {"type": "tool_result", "tool_use_id": tc.id, "content": result}
            ],
        }
