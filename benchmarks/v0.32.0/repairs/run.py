"""Paired fresh clients on macOS. Uses the already trusted Dobi Save commands."""

import json
import os
import shutil
import signal
import subprocess as sp
import sys
import tempfile
import time
from pathlib import Path as P

import tomllib

from suite import PROMPT, document, parse

HOME = P.home()
CLI = os.environ.get(
    "CODEX_APP_RUNTIME_CLI_PATH",
    "/Applications/ChatGPT.app/Contents/Resources/codex-cli/CodexCLI.app/Contents/MacOS/codex",
)
CLAUDE = shutil.which("claude")
adapter = HOME / ".codex/token-use-harness/desktop/codex-tuh-desktop"


def profile(client, opt, root):
    cfg = root / (".codex" if client == "cx" else ".claude")
    cfg.mkdir(mode=0o700)
    real = HOME / cfg.name
    env = dict(
        PATH="/Applications/ChatGPT.app/Contents/Resources/codex-cli/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin",
        LANG="en_US.UTF-8",
        HOME=str(root),
        NO_PROXY="127.0.0.1,localhost",
    )
    if client == "cx":
        env["CODEX_HOME"] = str(cfg)
        (cfg / "auth.json").symlink_to(real / "auth.json")
        name = "hooks.json"
    else:
        env["CLAUDE_CONFIG_DIR"] = str(cfg)
        name = "settings.json"
    if opt:
        groups = json.loads((real / name).read_text())["hooks"]
        hooks = {
            k: [g for g in groups[k] if "/token-use-harness/" in str(g)]
            for k in ["PostToolUse", "UserPromptSubmit"]
        }
        for k, gs in hooks.items():
            assert len(gs) == len(gs[0]["hooks"]) == 1
            cmd = gs[0]["hooks"][0]["command"]
            assert str(real / "token-use-harness") in cmd
            assert (
                "19a37bf6c25f"
                if k == "UserPromptSubmit"
                else "748147d31fd9"
                if client == "cx"
                else "80aefe773660"
            ) in cmd
        (cfg / name).write_text(json.dumps(dict(hooks=hooks)))
        if client == "cx":
            state = tomllib.loads((real / "config.toml").read_text())["hooks"]["state"]
            lines = []
            for k in ["post_tool_use", "user_prompt_submit"]:
                suffix = ":" + k + ":0:0"
                val = state[str(real / name) + suffix]["trusted_hash"]
                lines.append(
                    "[hooks.state."
                    + json.dumps(str(cfg / name) + suffix)
                    + "]\ntrusted_hash = "
                    + json.dumps(val)
                    + "\n"
                )
            (cfg / "config.toml").write_text("".join(lines))
            target = cfg / "token-use-harness"
            target.mkdir()
            shutil.copyfile(
                real / "token-use-harness/state.json", target / "state.json"
            )
    return env


def cla(d, env, opt, deadline=150):
    url = P("private/endpoint").read_text().strip()
    assert url.startswith("http://127.0.0.1:")
    env.update(
        ANTHROPIC_BASE_URL=url,
        ANTHROPIC_AUTH_TOKEN="ollama",
        ANTHROPIC_API_KEY="",
        CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1",
        CLAUDE_CODE_DISABLE_AUTO_MEMORY="1",
        CLAUDE_CODE_DISABLE_NONSTREAMING_FALLBACK="1",
        CLAUDE_CODE_EFFORT_LEVEL="low",
        MAX_THINKING_TOKENS="0",
    )
    with tempfile.TemporaryDirectory() as dbg:
        log = P(dbg) / "diagnostic.log"
        args = [
            CLAUDE,
            "-p",
            PROMPT,
            "--model",
            "qwen4:latest",
            "--setting-sources",
            "user" if opt else "",
            "--strict-mcp-config",
            "--disable-slash-commands",
            "--tools",
            "Bash",
            "--allowedTools",
            "Bash(cat repairs.txt)",
            "--permission-mode",
            "dontAsk",
            "--output-format",
            "stream-json",
            "--verbose",
            "--debug-file",
            str(log),
        ]
        start = time.monotonic()
        p = sp.run(
            args, env=env, cwd=d, text=True, capture_output=True, timeout=deadline
        )
        elapsed = time.monotonic() - start
        if p.returncode:
            raise RuntimeError(p.stderr[:180] + p.stdout[-250:])
        msgs = [json.loads(line) for line in p.stdout.splitlines()]
        x = msgs[-1]
        assert (
            x["type"] == "result"
            and not x["is_error"]
            and "qwen4:latest" in x["modelUsage"]
        )
        u = x["usage"]
        tools = [
            part
            for m in msgs
            if m["type"] == "user"
            for part in m["message"]["content"]
            if isinstance(part, dict) and part.get("type") == "tool_result"
        ]
        logs = log.read_text().splitlines()
        hooks = [
            s
            for s in logs
            if ("Hooks: PostToolUse:Bash " in s or "Hooks: UserPromptSubmit " in s)
            and "finished with status 0" in s
        ]
        cached = u["cache_read_input_tokens"]
        write = u["cache_creation_input_tokens"]
        return dict(
            elapsed=elapsed,
            answer=x["result"],
            input=u["input_tokens"] + cached + write,
            cached=cached,
            write=write,
            output=u["output_tokens"],
            tools=len(tools),
            hooks=len(hooks),
            toolchars=sum(len(str(t["content"])) for t in tools),
            model="qwen4:latest",
        )


def expire(*args):
    raise TimeoutError()


signal.signal(signal.SIGALRM, expire)


def codex(d, env, opt):
    cmd = [
        str(adapter) if opt else CLI,
        "app-server",
        "--analytics-default-enabled",
        "-c",
        "analytics.enabled=false",
        "-c",
        "features.code_mode_host=true",
        "--enable",
        "code_mode",
        "--enable",
        "code_mode_only",
        "-c",
        'model_reasoning_effort="low"',
    ]
    start = time.monotonic()
    with tempfile.TemporaryFile() as err:
        proc = sp.Popen(
            cmd,
            env=env,
            cwd=d,
            stdin=sp.PIPE,
            stdout=sp.PIPE,
            stderr=err,
            text=True,
            start_new_session=True,
        )

        def send(method, id, params):
            msg = dict(jsonrpc="2.0", method=method, params=params)
            if id:
                msg["id"] = id
            proc.stdin.write(json.dumps(msg) + "\n")
            proc.stdin.flush()
            if id:
                for line in proc.stdout:
                    x = json.loads(line)
                    if x.get("id") == id:
                        if "error" in x:
                            raise ValueError(str(x["error"])[:180])
                        return x["result"]
                raise RuntimeError("server quit")

        try:
            signal.alarm(150)
            send(
                "initialize",
                1,
                dict(
                    clientInfo=dict(
                        name="localbench", title="Benchmark", version="1.0.0"
                    ),
                    capabilities=dict(experimentalApi=True),
                ),
            )
            send("initialized", None, {})
            hooks = send("hooks/list", 4, {"cwds": [str(d)]})["data"][0]["hooks"]
            assert len(hooks) == 2 * opt and all(
                h["enabled"] and h["trustStatus"] == "trusted" for h in hooks
            ), [(h["eventName"], h["trustStatus"]) for h in hooks]
            info = send(
                "thread/start",
                2,
                dict(
                    cwd=str(d),
                    sandbox="read-only",
                    approvalPolicy="never",
                    model="gpt-6.3-astra",
                    ephemeral=True,
                ),
            )
            assert info["model"] == "gpt-6.3-astra"
            send(
                "turn/start",
                3,
                dict(
                    threadId=info["thread"]["id"],
                    effort="low",
                    input=[dict(type="text", text=PROMPT, text_elements=[])],
                ),
            )
            tools = []
            u = {}
            ans = ""
            for line in proc.stdout:
                x = json.loads(line)
                m = x.get("method", "")
                p = x.get("params", {})
                if m == "thread/tokenUsage/updated":
                    u = p["tokenUsage"]["total"]
                if m == "item/completed":
                    it = p["item"]
                    typ = it["type"]
                    if typ == "agentMessage":
                        ans = it["text"]
                    if typ == "commandExecution":
                        tools.append(len(str(it.get("aggregatedOutput") or "")))
                if m == "error":
                    print(str(p.get("error", {}).get("message"))[:140], flush=True)
                if m == "turn/completed":
                    elapsed = time.monotonic() - start
                    assert p["turn"]["status"] == "completed" and u, p["turn"]["status"]
                    assert u["totalTokens"] == u["inputTokens"] + u["outputTokens"]
                    return dict(
                        elapsed=elapsed,
                        answer=ans,
                        input=u["inputTokens"],
                        output=u["outputTokens"],
                        cached=u["cachedInputTokens"],
                        write=u.get("cacheWriteInputTokens", 0),
                        tools=len(tools),
                        toolchars=sum(tools),
                        hooks=len(hooks),
                        model=info["model"],
                    )
            raise RuntimeError("server ended")
        finally:
            signal.alarm(0)
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGTERM)
            proc.wait(timeout=10)


def run(client, i, opt, deadline=150):
    with (
        tempfile.TemporaryDirectory(prefix="repair-") as work,
        tempfile.TemporaryDirectory(prefix="profile-") as root,
    ):
        d = P(work).resolve()
        (d / "repairs.txt").write_text(document(i))
        env = profile(client, opt, P(root).resolve())
        x = codex(d, env, opt) if client == "cx" else cla(d, env, opt, deadline)
        x.update(client=client, batch=i, opt=opt)
        return x


if __name__ == "__main__":
    c = sys.argv[1]
    assert c in ("cl", "cx")
    for i in range(int(sys.argv[2]), int(sys.argv[3])):
        for opt in [i % 2, 1 - i % 2]:
            path = P(f"private/{c}-{i:03}-{opt}.json")
            if path.exists():
                continue
            x = run(c, i, opt)
            path.with_suffix(".tmp").write_text(json.dumps(x))
            path.with_suffix(".tmp").replace(path)
            print(
                i,
                opt,
                round(x["elapsed"], 2),
                x["input"],
                x["output"],
                x["tools"],
                x["hooks"],
                sum(bool(a) for a in parse(x["answer"])),
                flush=True,
            )
