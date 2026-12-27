"""Installed as an isolated executable. Only use standard library imports."""

import json
import os
import re
import selectors
import subprocess
import sys
from pathlib import Path


def app_server(args):
    """Match the desktop's stdio server, never a prompt containing its name."""
    i = 0
    while i < len(args) and args[i] in ("-c", "--config", "--enable", "--disable"):
        i += 2
    return (
        args[i : i + 1] == ["app-server"]
        and "--analytics-default-enabled" in args[i + 1 :]
        and "features.code_mode_host=true" in args
        and not any(
            x.split("=", 1)[0] in ("--code-mode-host", "--listen", "--help", "-h")
            for x in args
        )
    )


def preferences(root):
    folder = root / "token-use-harness"
    state = folder / "state.json"
    if folder.is_symlink() or state.is_symlink():
        raise ValueError("Linked profile")
    try:
        data = json.loads(state.read_bytes())
    except FileNotFoundError:
        data = {}
    if not isinstance(data, dict):
        raise ValueError("Unknown settings")
    if data.get("session_reuse", True) is not True or data.get("code_mode_disabled"):
        return None
    names = data.get("skip_commands", [])
    if (
        not isinstance(names, list)
        or len(names) > 32
        or not all(
            isinstance(name, str)
            and re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.+-]{0,63}", name)
            for name in names
        )
    ):
        raise ValueError("Unknown exclusions")
    return names


def connect(node, host, folder, skips):
    if not (os.access(host, os.X_OK) and Path(host).is_file()):
        raise ValueError("Missing Code Mode host")
    bridge = subprocess.Popen(
        [node, folder / "bridge.cjs", host, json.dumps(skips), str(os.getpid())],
        env={"PATH": os.defpath, "HOME": "/var/empty"},
        cwd=folder,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        start_new_session=True,
    )
    try:
        with bridge.stdout as output, selectors.DefaultSelector() as sel:
            sel.register(output, selectors.EVENT_READ)
            if not sel.select(5):
                raise ValueError("Bridge timeout")
            port = output.readline(8).strip()
        if not port.isdigit() or not 0 < int(port) <= 65535:
            raise ValueError("Invalid endpoint")
        return bridge, f"http://127.0.0.1:{int(port)}"
    except BaseException:
        if bridge.poll() is None:
            bridge.kill()
        bridge.wait()
        raise


def start(cli, node, host):
    """Replace this process with the bundled CLI, retaining PID and native I/O."""
    args = sys.argv[1:]
    env = os.environ.copy()
    env.pop("CODEX_CLI_PATH", None)
    if env.get("CODEX_APP_RUNTIME_CLI_PATH") == str(Path(__file__).resolve()):
        env["CODEX_APP_RUNTIME_CLI_PATH"] = cli
    bridge = None
    if app_server(args):
        try:
            root = Path(env.get("CODEX_HOME") or Path.home() / ".codex").expanduser()
            if not root.is_absolute():
                raise ValueError("Unknown profile")
            skips = preferences(root)
            if skips is not None:
                bridge, url = connect(
                    node, host, Path(__file__).resolve().parent, skips
                )
                args = [*args, "--code-mode-host", url]
                env["TOKEN_USE_HARNESS_DISPLAY"] = "1"
                for key in ("NO_PROXY", "no_proxy"):
                    old = os.getenv(key) or os.getenv(key.swapcase()) or ""
                    env[key] = (old + "," if old else "") + "127.0.0.1"
        except (OSError, ValueError, RecursionError):
            print(
                "Token Use Harness could not start. Using native Codex.",
                file=sys.stderr,
            )
    try:
        os.execve(cli, [cli, *args], env)
    finally:
        if bridge is not None:
            bridge.kill()
            bridge.wait()
