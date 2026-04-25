from __future__ import annotations

from pathlib import Path
from typing import Any

from prompt_toolkit import PromptSession
from prompt_toolkit.history import InMemoryHistory
from prompt_toolkit.styles import Style
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.text import Text
import rich.box as box

_PROMPT_STYLE = Style.from_dict({"prompt": "ansicyan bold"})

_console = Console()


class CLI:
    def __init__(self):
        self._session: PromptSession = PromptSession(
            history=InMemoryHistory(), style=_PROMPT_STYLE
        )
        self._streaming_text: list[str] = []
        self._in_stream: bool = False

    # ── startup ───────────────────────────────────────────────────────────────

    def print_header(self, working_dir: Path, ollama_ok: bool, claude_ok: bool) -> None:
        backends = []
        if ollama_ok:
            backends.append("[green]Ollama ✓[/green]")
        else:
            backends.append("[red]Ollama ✗[/red]")
        if claude_ok:
            backends.append("[blue]Claude ✓[/blue]")
        else:
            backends.append("[dim]Claude (no key)[/dim]")

        _console.print(
            Panel(
                f"[bold cyan]AI Coder[/bold cyan]  —  offline-first coding assistant\n"
                f"[dim]cwd:[/dim] {working_dir}\n"
                f"[dim]backends:[/dim] {' · '.join(backends)}\n"
                f"[dim]/help  /clear  /models  /cost  /cwd <path>  /exit[/dim]",
                box=box.ROUNDED,
                border_style="cyan",
            )
        )

    def print_help(self) -> None:
        _console.print(
            Panel(
                "[bold]Commands[/bold]\n\n"
                "  [cyan]/help[/cyan]           This message\n"
                "  [cyan]/clear[/cyan]          Clear conversation history\n"
                "  [cyan]/models[/cyan]         List available local models\n"
                "  [cyan]/model <name>[/cyan]   Force a specific model for next turn\n"
                "  [cyan]/cost[/cyan]           Show Claude API tokens used this session\n"
                "  [cyan]/cwd <path>[/cyan]     Change working directory\n"
                "  [cyan]/exit[/cyan]           Quit",
                box=box.ROUNDED,
                border_style="dim",
            )
        )

    # ── input ─────────────────────────────────────────────────────────────────

    def get_input(self) -> str:
        return self._session.prompt([("class:prompt", "\n> ")])

    # ── routing banner ────────────────────────────────────────────────────────

    def print_routing(self, model: str, tier: str, analysis_str: str) -> None:
        icon = "☁" if tier == "cloud" else "⚡"
        color = "blue" if tier == "cloud" else "green"
        _console.print(
            f"  [{color}]{icon} {model}[/{color}]  [dim]{analysis_str}[/dim]"
        )

    # ── streaming response ────────────────────────────────────────────────────

    def stream_start(self) -> None:
        self._streaming_text = []
        self._in_stream = True
        _console.print()

    def stream_chunk(self, chunk: str) -> None:
        if self._in_stream:
            _console.print(chunk, end="", markup=False, highlight=False)
            self._streaming_text.append(chunk)

    def stream_end(self) -> str:
        full = "".join(self._streaming_text)
        self._in_stream = False
        self._streaming_text = []
        _console.print()  # newline after stream
        # Re-render markdown code blocks nicely (they don't render well inline)
        if "```" in full:
            _console.print(Markdown(full))
        return full

    # ── tool calls ────────────────────────────────────────────────────────────

    def print_tool_call(self, name: str, args: dict[str, Any]) -> None:
        arg_str = ", ".join(
            f"{k}={repr(v)[:60]}" for k, v in args.items()
        )
        _console.print(f"  [yellow]⚙ {name}({arg_str})[/yellow]")

    def print_tool_result(self, result: str) -> None:
        preview = result[:120].replace("\n", " ")
        if len(result) > 120:
            preview += "…"
        _console.print(f"  [dim green]  → {preview}[/dim green]")

    # ── model pull ────────────────────────────────────────────────────────────

    def print_pull_start(self, model: str) -> None:
        _console.print(f"\n[yellow]Model [bold]{model}[/bold] not found locally — pulling…[/yellow]")

    def print_pull_progress(self, status: str) -> None:
        _console.print(f"  {status}", end="\r")

    def print_pull_done(self, model: str) -> None:
        _console.print(f"\n[green]✓ {model} ready[/green]")

    # ── misc ─────────────────────────────────────────────────────────────────

    def print_error(self, msg: str) -> None:
        _console.print(f"[bold red]Error:[/bold red] {msg}")

    def print_warning(self, msg: str) -> None:
        _console.print(f"[yellow]Warning:[/yellow] {msg}")

    def print_info(self, msg: str) -> None:
        _console.print(f"[dim]{msg}[/dim]")

    def print_success(self, msg: str) -> None:
        _console.print(f"[green]{msg}[/green]")

    def print_models(self, models: list[str]) -> None:
        if not models:
            _console.print("[dim]No local models found. Run setup.sh to pull models.[/dim]")
            return
        _console.print("[bold]Available local models:[/bold]")
        for m in models:
            _console.print(f"  • {m}")

    def print_cost(self, tokens: int) -> None:
        # Rough estimate: claude-sonnet ~$3/$15 per 1M in/out tokens
        est = tokens / 1_000_000 * 9  # avg blended
        _console.print(
            f"[dim]Claude tokens used this session: [bold]{tokens:,}[/bold] "
            f"(~${est:.4f} est.)[/dim]"
        )
