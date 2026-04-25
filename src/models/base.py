from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Generator, Iterator


@dataclass
class ToolCall:
    id: str
    name: str
    args: dict[str, Any]

    def to_ollama_tool_message(self) -> dict:
        return {"role": "tool", "content": ""}  # filled in by agent

    def to_claude_tool_result(self, result: str) -> dict:
        return {
            "role": "user",
            "content": [
                {
                    "type": "tool_result",
                    "tool_use_id": self.id,
                    "content": result,
                }
            ],
        }


@dataclass
class StreamEvent:
    type: str  # "text" | "tool_calls" | "error"
    content: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)


# Type alias for streaming generators
StreamGenerator = Generator[StreamEvent, None, None]


SYSTEM_PROMPT = """\
You are an expert software engineer assistant that works like Claude Code.
You help with any coding task in the user's working directory.

You have tools to read/write files, run shell commands, and search code.
Always read relevant files before proposing changes.
Make minimal, focused edits — never rewrite what isn't broken.
When you cannot complete a task (missing tools, no internet), say so clearly.
Show file paths when referencing code (e.g. src/main.py:42).
"""
