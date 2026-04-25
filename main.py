#!/usr/bin/env python3
"""
AI Coder — offline-first coding assistant.

Usage:
    python main.py               # interactive session in cwd
    python main.py /path/to/dir  # start in a specific directory
"""
from __future__ import annotations

import sys
from pathlib import Path

from src.config import Config
from src.agent import Agent


def main() -> None:
    config = Config.from_env()

    # Optional: pass a working directory as the first argument
    if len(sys.argv) > 1:
        target = Path(sys.argv[1]).expanduser().resolve()
        if target.is_dir():
            config.working_dir = target
        else:
            print(f"Error: '{sys.argv[1]}' is not a directory.", file=sys.stderr)
            sys.exit(1)

    agent = Agent(config)
    agent.run()


if __name__ == "__main__":
    main()
