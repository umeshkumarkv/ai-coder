from __future__ import annotations

from pathlib import Path

from src.cli.interface import CLI
from src.config import Config
from src.context.manager import ConversationManager
from src.models.claude_client import ClaudeClient
from src.models.ollama_client import OllamaClient
from src.router.classifier import classify
from src.router.router import Router
from src.tools import definitions as tool_defs
from src.tools.executor import ToolExecutor

_MAX_TOOL_ITERATIONS = 10


class Agent:
    def __init__(self, config: Config):
        self._config = config
        self._router = Router(config)
        self._context = ConversationManager()
        self._tools = ToolExecutor(config.working_dir)
        self._cli = CLI()
        self._forced_model: str | None = None  # set by /model command

    # ── main loop ─────────────────────────────────────────────────────────────

    def run(self) -> None:
        self._cli.print_header(
            working_dir=self._config.working_dir,
            ollama_ok=self._check_ollama(),
            claude_ok=self._router.cloud_available(),
        )

        while True:
            try:
                user_input = self._cli.get_input().strip()
            except (KeyboardInterrupt, EOFError):
                self._cli.print_info("\nBye!")
                break

            if not user_input:
                continue

            if self._handle_command(user_input):
                continue

            self._respond(user_input)

    # ── command handler ───────────────────────────────────────────────────────

    def _handle_command(self, text: str) -> bool:
        """Returns True if the input was a slash command."""
        if not text.startswith("/"):
            return False

        parts = text.split(maxsplit=1)
        cmd = parts[0].lower()
        arg = parts[1] if len(parts) > 1 else ""

        if cmd in ("/exit", "/quit"):
            raise SystemExit(0)

        if cmd == "/clear":
            self._context.clear()
            self._cli.print_success("Conversation cleared.")

        elif cmd == "/help":
            self._cli.print_help()

        elif cmd == "/models":
            self._cli.print_models(self._router.available_local_models())

        elif cmd == "/model":
            if arg:
                self._forced_model = arg
                self._cli.print_success(f"Forcing model: {arg} (until /model reset)")
            else:
                self._forced_model = None
                self._cli.print_success("Model override cleared — back to auto-routing.")

        elif cmd == "/cost":
            self._cli.print_cost(self._context.claude_tokens_used)

        elif cmd == "/cwd":
            if arg:
                new_dir = Path(arg).expanduser().resolve()
                if new_dir.is_dir():
                    self._config.working_dir = new_dir
                    self._tools = ToolExecutor(new_dir)
                    self._cli.print_success(f"Working directory: {new_dir}")
                else:
                    self._cli.print_error(f"Directory not found: {arg}")
            else:
                self._cli.print_info(str(self._config.working_dir))

        else:
            self._cli.print_warning(f"Unknown command: {cmd}  (try /help)")

        return True

    # ── respond ───────────────────────────────────────────────────────────────

    def _respond(self, user_input: str) -> None:
        # Classify & route
        analysis = classify(
            user_input,
            history_len=self._context.turn_count,
        )

        if self._forced_model:
            model_name = self._forced_model
            tier = "cloud" if "claude" in self._forced_model.lower() else "local"
        else:
            decision = self._router.decide(analysis)
            model_name = decision.model_name
            tier = decision.tier

        self._cli.print_routing(model_name, tier, str(analysis))

        # Get the right client
        try:
            client = self._router.get_client(tier)
        except RuntimeError as e:
            self._cli.print_error(str(e))
            return

        # Ensure model is pulled (Ollama only)
        if isinstance(client, OllamaClient) and not client.model_exists(model_name):
            self._pull_model(client, model_name)

        # Add user message and run agent loop
        self._context.add_user(user_input)
        try:
            response = self._agent_loop(client, model_name, tier)
        except Exception as e:
            self._cli.print_error(f"Model error: {e}")
            self._context._messages.pop()  # remove the user message we just added
            return

        if response:
            self._context.add_assistant(response)

    # ── agentic tool loop ─────────────────────────────────────────────────────

    def _agent_loop(self, client, model_name: str, tier: str) -> str:
        messages = self._context.get_messages(include_system=True)
        tools_ollama = tool_defs.to_ollama()
        tools_claude = tool_defs.to_claude()

        is_claude = isinstance(client, ClaudeClient)
        tools = tools_claude if is_claude else tools_ollama

        full_response = ""

        for iteration in range(_MAX_TOOL_ITERATIONS):
            # Stream and collect
            text_chunks: list[str] = []
            tool_calls = []

            self._cli.stream_start()

            for event in client.stream_with_tools(messages, model_name, tools):
                if event.type == "text":
                    self._cli.stream_chunk(event.content)
                    text_chunks.append(event.content)
                elif event.type == "tool_calls":
                    tool_calls = event.tool_calls

            text = "".join(text_chunks)
            self._cli.stream_end()

            if not tool_calls:
                full_response = text
                break

            # ── handle tool calls ─────────────────────────────────────────────
            # Append assistant's tool-call message (format differs per client)
            if is_claude:
                messages.append(
                    ClaudeClient.make_tool_calls_message(text, tool_calls)
                )
            else:
                messages.append(
                    OllamaClient.make_tool_calls_message(text, tool_calls)
                )

            # Execute each tool and append result
            for tc in tool_calls:
                self._cli.print_tool_call(tc.name, tc.args)
                result = self._tools.execute(tc.name, tc.args)
                self._cli.print_tool_result(result)

                if is_claude:
                    messages.append(ClaudeClient.make_tool_result_message(tc, result))
                else:
                    messages.append(OllamaClient.make_tool_result_message(result))

        else:
            self._cli.print_warning("Reached maximum tool iterations.")

        # Sync the running messages (which include tool turns) back to context
        # by replacing everything after the last user message.
        self._sync_messages_to_context(messages)

        return full_response

    def _sync_messages_to_context(self, messages: list[dict]) -> None:
        """
        The agent loop builds its own message list from scratch each turn.
        After the loop, replace the stored context with the loop's final state
        (minus the system message at index 0).
        """
        # messages[0] is the system prompt injected by get_messages()
        self._context._messages = messages[1:]

    # ── model pull ────────────────────────────────────────────────────────────

    def _pull_model(self, client: OllamaClient, model_name: str) -> None:
        self._cli.print_pull_start(model_name)
        for event in client.pull_model(model_name):
            self._cli.print_pull_progress(event.content)
        self._cli.print_pull_done(model_name)

    # ── helpers ───────────────────────────────────────────────────────────────

    def _check_ollama(self) -> bool:
        from src.models.ollama_client import OllamaClient as _OC
        return _OC(self._config.ollama_host).is_available()
