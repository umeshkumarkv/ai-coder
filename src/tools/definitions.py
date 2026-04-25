"""
Unified tool definitions — converted to Ollama or Claude format by each client.
"""
from __future__ import annotations

# Each entry: name, description, properties dict, required list
_TOOLS = [
    {
        "name": "read_file",
        "description": "Read the contents of a file. Optionally limit to a line range.",
        "properties": {
            "file_path": {"type": "string", "description": "Path to the file (relative to working dir)"},
            "start_line": {"type": "integer", "description": "First line to read (1-indexed, optional)"},
            "end_line": {"type": "integer", "description": "Last line to read (inclusive, optional)"},
        },
        "required": ["file_path"],
    },
    {
        "name": "write_file",
        "description": "Write (create or overwrite) a file with the given content.",
        "properties": {
            "file_path": {"type": "string", "description": "Path to write"},
            "content": {"type": "string", "description": "Full file content"},
        },
        "required": ["file_path", "content"],
    },
    {
        "name": "edit_file",
        "description": (
            "Edit a file by replacing an exact block of text with new text. "
            "Use read_file first to get the exact existing text."
        ),
        "properties": {
            "file_path": {"type": "string", "description": "Path to the file"},
            "old_content": {"type": "string", "description": "The exact text to replace"},
            "new_content": {"type": "string", "description": "Replacement text"},
        },
        "required": ["file_path", "old_content", "new_content"],
    },
    {
        "name": "list_directory",
        "description": "List files and subdirectories at the given path.",
        "properties": {
            "path": {"type": "string", "description": "Directory path (default: working directory)"},
        },
        "required": [],
    },
    {
        "name": "run_command",
        "description": "Run a shell command and return its stdout + stderr (30 s timeout).",
        "properties": {
            "command": {"type": "string", "description": "Shell command to run"},
        },
        "required": ["command"],
    },
    {
        "name": "search_files",
        "description": "Search file contents for a regex pattern (like grep -rn).",
        "properties": {
            "pattern": {"type": "string", "description": "Regex or literal string to search for"},
            "path": {"type": "string", "description": "Directory to search in (default: working dir)"},
            "file_glob": {"type": "string", "description": "Limit to matching files, e.g. '*.py'"},
        },
        "required": ["pattern"],
    },
    {
        "name": "find_files",
        "description": "Find files by name/glob pattern (like find / glob).",
        "properties": {
            "pattern": {"type": "string", "description": "Glob pattern, e.g. '**/*.py' or 'main.*'"},
            "path": {"type": "string", "description": "Base directory (default: working dir)"},
        },
        "required": ["pattern"],
    },
]


def to_ollama() -> list[dict]:
    result = []
    for t in _TOOLS:
        result.append(
            {
                "type": "function",
                "function": {
                    "name": t["name"],
                    "description": t["description"],
                    "parameters": {
                        "type": "object",
                        "properties": t["properties"],
                        "required": t["required"],
                    },
                },
            }
        )
    return result


def to_claude() -> list[dict]:
    result = []
    for t in _TOOLS:
        result.append(
            {
                "name": t["name"],
                "description": t["description"],
                "input_schema": {
                    "type": "object",
                    "properties": t["properties"],
                    "required": t["required"],
                },
            }
        )
    return result
