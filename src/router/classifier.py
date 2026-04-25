from __future__ import annotations

import re
from dataclasses import dataclass, field

# (pattern, score_delta) — higher delta = more complex
_COMPLEX = [
    (r"\barchitect\b", 3),
    (r"\bsystem\s+design\b", 4),
    (r"\bmicroservice\b", 3),
    (r"\bscalab\w+\b", 3),
    (r"\bsecurity\b", 2),
    (r"\bconcurrenc\w+\b", 2),
    (r"\brace\s+condition\b", 3),
    (r"\brefactor\s+(?:all|entire|whole)\b", 3),
    (r"\bmigrat\w+\b", 2),
    (r"\boptimiz\w+\s+(?:entire|whole|all)\b", 2),
    (r"\bwhy\s+(?:is|does|did|doesn'?t|isn'?t)\b", 2),
    (r"\bdebugg?\b", 1),
    (r"\bperformance\b", 1),
    (r"\btest\s+(?:suite|coverage|strategy)\b", 2),
]

_SIMPLE = [
    (r"\bexplain\s+this\b", -2),
    (r"\bwhat\s+(?:is|does|are)\b", -1),
    (r"\badd\s+(?:a\s+)?comment\b", -2),
    (r"\bfix\s+(?:the\s+)?typo\b", -3),
    (r"\bsimple\b", -1),
    (r"\bbasic\b", -1),
    (r"\bquick\b", -1),
    (r"\bsnippet\b", -1),
    (r"\bhow\s+do\s+i\b", -1),
]

_FILE_RE = re.compile(r"\b[\w/.\-]+\.\w{2,6}\b")


@dataclass
class TaskAnalysis:
    complexity: int          # 0–10
    task_type: str           # explain | fix | generate | refactor | architect | debug
    files_mentioned: list[str] = field(default_factory=list)
    needs_execution: bool = False

    def __str__(self) -> str:
        return (
            f"complexity={self.complexity}/10  "
            f"type={self.task_type}  "
            f"files={len(self.files_mentioned)}"
        )


def classify(message: str, history_len: int = 0, file_count: int = 0) -> TaskAnalysis:
    score = 4  # neutral baseline

    # Message length
    words = len(message.split())
    if words > 120:
        score += 2
    elif words > 60:
        score += 1
    elif words < 12:
        score -= 2

    # File mentions
    files = _FILE_RE.findall(message)
    unique_files = list(dict.fromkeys(files))  # preserve order, deduplicate
    if len(unique_files) > 3:
        score += 2
    elif len(unique_files) > 1:
        score += 1

    # Keyword signals
    for pattern, delta in _COMPLEX:
        if re.search(pattern, message, re.IGNORECASE):
            score += delta
    for pattern, delta in _SIMPLE:
        if re.search(pattern, message, re.IGNORECASE):
            score += delta

    # Long conversation = accumulated context = harder task
    if history_len > 15:
        score += 1

    # Large codebase → harder to reason about
    if file_count > 50:
        score += 1

    score = max(0, min(10, score))

    # Task type
    low = message.lower()
    if any(k in low for k in ("explain", "what is", "what does", "how does", "what are")):
        task_type = "explain"
    elif any(k in low for k in ("architect", "design system", "system design", "structure")):
        task_type = "architect"
    elif any(k in low for k in ("refactor", "reorganize", "restructure", "clean up")):
        task_type = "refactor"
    elif any(k in low for k in ("debug", "trace", "investigate", "diagnose")):
        task_type = "debug"
    elif any(k in low for k in ("fix", "bug", "error", "broken", "fail", "crash", "exception")):
        task_type = "fix"
    else:
        task_type = "generate"

    needs_execution = any(
        k in low for k in ("run", "execute", "test", "install", "build", "deploy")
    )

    return TaskAnalysis(
        complexity=score,
        task_type=task_type,
        files_mentioned=unique_files,
        needs_execution=needs_execution,
    )
