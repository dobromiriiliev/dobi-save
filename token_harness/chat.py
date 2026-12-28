"""Start one Codex or Claude Code client with temporary local model routing."""

import json
import os
from pathlib import Path
import subprocess

from .launcher import executable
from .local import HOST, local_info, server

CONTEXT = 65536


def client_args(client, port, model, question):
    base = f"http://{HOST}:{port}"
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(
        ("ANTHROPIC_", "OPENAI_", "CLAUDE_CODE_USE_", "CLAUDE_CODE_OAUTH_TOKEN",
         "CODEX_API_KEY", "CODEX_THREAD_ID", "CODEX_SESSION_ID"))}
    env.update(NO_PROXY=HOST + ",localhost", no_proxy=HOST + ",localhost")
    if client == "claude":
        # A user-level environment override can take precedence over the
        # subprocess environment. Never rewrite it or send prompts elsewhere.
        root = Path(env.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
        settings = root / "settings.json"
        if settings.exists():
            config = json.loads(settings.read_bytes())
            if (not isinstance(config, dict) or not isinstance(config.get("env", {}), dict)
                    or any(k.upper().startswith(("ANTHROPIC_", "CLAUDE_CODE_USE_"))
                           for k in config.get("env", {}))):
                raise ValueError("check Claude Code provider settings before local chat")
        env.update(ANTHROPIC_AUTH_TOKEN="ollama", ANTHROPIC_API_KEY="",
                   ANTHROPIC_BASE_URL=base, CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1")
        args = [str(executable("claude")), "--model", model, "--setting-sources", "user",
                "--strict-mcp-config", "--disable-slash-commands"]
        if question is not None:
            args += ["--permission-mode", "dontAsk", "--no-session-persistence", "-p", "--", question]
    else:
        provider = ('model_providers.dobi_local={name="Dobi Ollama",base_url="' +
                    base + '/v1",wire_api="responses"}')
        args = [str(executable("codex")), "-c", provider, "-c", 'model_provider="dobi_local"']
        if question is not None:
            args += ["--disable", "apps", "--disable", "plugins", "-a", "never",
                     "exec", "--ephemeral", "--skip-git-repo-check", "--web-search",
                     "disabled", "--no-read-memories", "--no-subagents"]
        else:
            args += ["-c", 'web_search="disabled"']
        args += ["-m", model]
        if question is not None:
            args += ["--", question]
    return args, env


def run(opts):
    if opts.query is not None and not opts.query.strip():
        raise ValueError("use a nonempty question or omit -q for an interactive session")
    with server(11434, True, context=CONTEXT) as port:
        model, size, capabilities = local_info(port, opts.model)
        if size < CONTEXT or "tools" not in capabilities:
            raise ValueError("local chat requires a tool-capable model with at least 64K context")
        args, env = client_args(opts.client, port, model, opts.query)
        return subprocess.run(args, env=env).returncode


def add_commands(commands):
    cmd = commands.add_parser("chat", help="run one client with a local Ollama chat model")
    cmd.add_argument("client", choices=["codex", "claude"])
    cmd.add_argument("--model", default="qwen4:latest", help="installed tool-capable tag")
    cmd.add_argument("--query", "-q", help="ask once and exit, default is interactive")
    cmd.set_defaults(handler=run)
