from __future__ import annotations

import json
from typing import Any

import httpx

from .base import StreamEvent, StreamGenerator, ToolCall


class OllamaClient:
    def __init__(self, host: str = "http://localhost:11434"):
        self.host = host.rstrip("/")
        self._http = httpx.Client(timeout=180.0)

    # ── availability ──────────────────────────────────────────────────────────

    def is_available(self) -> bool:
        try:
            r = self._http.get(f"{self.host}/api/tags", timeout=5)
            return r.status_code == 200
        except Exception:
            return False

    def list_models(self) -> list[str]:
        try:
            r = self._http.get(f"{self.host}/api/tags")
            return [m["name"] for m in r.json().get("models", [])]
        except Exception:
            return []

    def model_exists(self, model_name: str) -> bool:
        base = model_name.split(":")[0]
        return any(m == model_name or m.startswith(base + ":") for m in self.list_models())

    def pull_model(self, model_name: str) -> StreamGenerator:
        """Stream pull-progress events as text StreamEvents."""
        with self._http.stream(
            "POST", f"{self.host}/api/pull", json={"name": model_name}
        ) as resp:
            for line in resp.iter_lines():
                if line:
                    data = json.loads(line)
                    status = data.get("status", "")
                    completed = data.get("completed", 0)
                    total = data.get("total", 0)
                    if total:
                        pct = int(completed / total * 100)
                        yield StreamEvent(type="text", content=f"{status} {pct}%\r")
                    else:
                        yield StreamEvent(type="text", content=f"{status}\n")

    # ── chat ──────────────────────────────────────────────────────────────────

    def stream_with_tools(
        self,
        messages: list[dict],
        model: str,
        tools: list[dict] | None = None,
    ) -> StreamGenerator:
        """
        Stream a chat completion.
        Yields StreamEvent(type="text") for each token.
        Yields StreamEvent(type="tool_calls") once at the end if tool calls are present.
        """
        payload: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "stream": True,
        }
        if tools:
            payload["tools"] = tools

        with self._http.stream(
            "POST", f"{self.host}/api/chat", json=payload
        ) as resp:
            for line in resp.iter_lines():
                if not line:
                    continue
                data = json.loads(line)
                msg = data.get("message", {})

                content = msg.get("content", "")
                if content:
                    yield StreamEvent(type="text", content=content)

                if data.get("done") and msg.get("tool_calls"):
                    tcs = [
                        ToolCall(
                            id=str(i),
                            name=tc["function"]["name"],
                            args=tc["function"]["arguments"],
                        )
                        for i, tc in enumerate(msg["tool_calls"])
                    ]
                    yield StreamEvent(type="tool_calls", tool_calls=tcs)

    # ── message helpers ───────────────────────────────────────────────────────

    @staticmethod
    def make_tool_calls_message(text: str, tool_calls: list[ToolCall]) -> dict:
        return {
            "role": "assistant",
            "content": text or "",
            "tool_calls": [
                {"function": {"name": tc.name, "arguments": tc.args}}
                for tc in tool_calls
            ],
        }

    @staticmethod
    def make_tool_result_message(result: str) -> dict:
        return {"role": "tool", "content": result}
