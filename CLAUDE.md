# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this project is

**AI Coder** — an offline-first CLI coding assistant that works like Claude Code.
It routes tasks to local Ollama models (Qwen2.5-Coder, Llama) by default and escalates to the Claude API only when complexity warrants it (or not at all if no API key is set).

## Setup & Run

```bash
# First-time setup (installs Python deps + pulls Ollama models)
bash setup.sh

# Run
python main.py              # in current directory
python main.py /path/to/dir # in a specific directory
```

## Development commands

```bash
pip install -r requirements.txt   # install deps only
python main.py                    # run the assistant
```

## Architecture

```
main.py                  Entry point — reads CLI args, calls Agent.run()
src/config.py            Config dataclass, loaded from .env via python-dotenv
src/agent.py             Main REPL + agentic tool loop (the core logic)

src/router/
  classifier.py          Heuristic complexity scorer (0–10) based on keywords/length/files
  router.py              Selects model tier (fast/balanced/powerful/cloud) from score

src/models/
  base.py                Shared types: ToolCall, StreamEvent, SYSTEM_PROMPT
  ollama_client.py       Streams from Ollama /api/chat, handles tool_calls in final chunk
  claude_client.py       Streams from Anthropic SDK, extracts tool_use from final message

src/tools/
  definitions.py         Unified tool schemas → to_ollama() / to_claude() formatters
  executor.py            Executes tools: read_file, write_file, edit_file, list_directory,
                         run_command, search_files, find_files

src/context/manager.py   Conversation history with turn trimming (max 40 turns)
src/cli/interface.py     Rich + prompt_toolkit terminal UI (streaming, tool indicators)
```

## Key design decisions

**Routing logic** — `classifier.py` scores a message 0–10 using keyword weights and message length. The score maps to model tiers:
- 0–3 → fast (`qwen2.5-coder:1.5b`)
- 4–6 → balanced (`qwen2.5-coder:7b`)
- 7–8 → powerful (`qwen2.5-coder:14b`)
- 9–10 → cloud (`claude-sonnet-4-6`) if `ANTHROPIC_API_KEY` is set, else best local

**Tool calling loop** — `agent.py:_agent_loop` streams from the model, collects tool calls at end of stream, executes them, appends results, then loops. Terminates when the model returns text with no tool calls (max 10 iterations).

**Message format differences** — Ollama and Claude use incompatible tool-call message formats. `ollama_client.py` and `claude_client.py` each provide static `make_tool_calls_message` / `make_tool_result_message` helpers that the agent uses based on which client is active.

**No Claude = fully offline** — if `ANTHROPIC_API_KEY` is absent, high-complexity tasks fall back to `qwen2.5-coder:14b`. If Ollama is also unavailable, the agent reports the error and refuses gracefully.

## Environment variables (`.env`)

| Variable | Default | Purpose |
|---|---|---|
| `ANTHROPIC_API_KEY` | _(empty)_ | Enables Claude fallback |
| `OLLAMA_HOST` | `http://localhost:11434` | Ollama server URL |
| `FAST_MODEL` | `qwen2.5-coder:1.5b` | Tier 1 model |
| `BALANCED_MODEL` | `qwen2.5-coder:7b` | Tier 2 model |
| `POWERFUL_MODEL` | `qwen2.5-coder:14b` | Tier 3 model |
| `CLOUD_MODEL` | `claude-sonnet-4-6` | Cloud model |
| `CLOUD_THRESHOLD` | `9` | Min score to use cloud |
| `POWERFUL_THRESHOLD` | `7` | Min score for powerful local |
| `BALANCED_THRESHOLD` | `4` | Min score for balanced |
