from __future__ import annotations

import glob as _glob
import subprocess
from pathlib import Path
from typing import Any

_MAX_OUTPUT = 8_000  # chars — keep context manageable


class ToolExecutor:
    def __init__(self, working_dir: Path):
        self.working_dir = working_dir.resolve()

    def execute(self, name: str, args: dict[str, Any]) -> str:
        handlers = {
            "read_file": self._read_file,
            "write_file": self._write_file,
            "edit_file": self._edit_file,
            "list_directory": self._list_directory,
            "run_command": self._run_command,
            "search_files": self._search_files,
            "find_files": self._find_files,
        }
        fn = handlers.get(name)
        if fn is None:
            return f"Unknown tool: {name}"
        try:
            return fn(**args)
        except TypeError as e:
            return f"Bad arguments for {name}: {e}"
        except Exception as e:
            return f"Error in {name}: {e}"

    # ── path helper ───────────────────────────────────────────────────────────

    def _resolve(self, path: str) -> Path:
        p = Path(path)
        return p if p.is_absolute() else self.working_dir / p

    # ── tools ─────────────────────────────────────────────────────────────────

    def _read_file(
        self, file_path: str, start_line: int | None = None, end_line: int | None = None
    ) -> str:
        p = self._resolve(file_path)
        if not p.exists():
            return f"File not found: {file_path}"
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except Exception as e:
            return f"Cannot read {file_path}: {e}"

        lines = text.splitlines()
        if start_line is not None or end_line is not None:
            s = (start_line or 1) - 1
            e_ = end_line or len(lines)
            lines = lines[s:e_]
            text = "\n".join(f"{s + i + 1}: {l}" for i, l in enumerate(lines))
        return _truncate(text)

    def _write_file(self, file_path: str, content: str) -> str:
        p = self._resolve(file_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
        return f"Written {len(content)} chars to {file_path}"

    def _edit_file(self, file_path: str, old_content: str, new_content: str) -> str:
        p = self._resolve(file_path)
        if not p.exists():
            return f"File not found: {file_path}"
        current = p.read_text(encoding="utf-8")
        if old_content not in current:
            # Try to give a helpful diff hint
            return (
                f"Could not find the specified text in {file_path}.\n"
                "Use read_file to check the exact current content before editing."
            )
        updated = current.replace(old_content, new_content, 1)
        p.write_text(updated, encoding="utf-8")
        old_lines = old_content.count("\n") + 1
        new_lines = new_content.count("\n") + 1
        return f"Edited {file_path}: replaced {old_lines} line(s) with {new_lines} line(s)"

    def _list_directory(self, path: str = ".") -> str:
        p = self._resolve(path)
        if not p.exists():
            return f"Directory not found: {path}"
        if not p.is_dir():
            return f"Not a directory: {path}"
        items = sorted(p.iterdir(), key=lambda x: (x.is_file(), x.name))
        if not items:
            return "(empty)"
        lines = []
        for item in items:
            prefix = "📁" if item.is_dir() else "📄"
            lines.append(f"{prefix} {item.name}")
        return "\n".join(lines)

    def _run_command(self, command: str) -> str:
        try:
            result = subprocess.run(
                command,
                shell=True,
                capture_output=True,
                text=True,
                cwd=self.working_dir,
                timeout=30,
            )
            output = result.stdout + result.stderr
            if not output.strip():
                return f"(exit code {result.returncode}, no output)"
            return _truncate(output)
        except subprocess.TimeoutExpired:
            return "Command timed out after 30 seconds."
        except Exception as e:
            return f"Failed to run command: {e}"

    def _search_files(
        self, pattern: str, path: str = ".", file_glob: str | None = None
    ) -> str:
        search_path = self._resolve(path)
        # Prefer ripgrep, fall back to grep
        for tool in ("rg", "grep"):
            if tool == "rg":
                cmd = ["rg", "--no-heading", "-n", pattern]
                if file_glob:
                    cmd += ["-g", file_glob]
                cmd.append(str(search_path))
            else:
                cmd = ["grep", "-rn", pattern, str(search_path)]
                if file_glob:
                    cmd += ["--include", file_glob]
            try:
                r = subprocess.run(
                    cmd, capture_output=True, text=True, timeout=15, cwd=self.working_dir
                )
                out = r.stdout.strip()
                if r.returncode == 127:  # command not found
                    continue
                return _truncate(out) if out else "No matches found."
            except subprocess.TimeoutExpired:
                return "Search timed out."
            except FileNotFoundError:
                continue
        return "Neither rg nor grep is available."

    def _find_files(self, pattern: str, path: str = ".") -> str:
        base = self._resolve(path)
        matches = _glob.glob(str(base / pattern), recursive=True)
        rel = []
        for m in sorted(matches)[:100]:
            try:
                rel.append(str(Path(m).relative_to(self.working_dir)))
            except ValueError:
                rel.append(m)
        return "\n".join(rel) if rel else "No files found."


def _truncate(text: str) -> str:
    if len(text) > _MAX_OUTPUT:
        return text[:_MAX_OUTPUT] + f"\n\n… (truncated, {len(text)} chars total)"
    return text
