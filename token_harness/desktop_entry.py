"""Installed as an isolated executable. Only use standard library imports."""

import json
import os
import re
import selectors
import subprocess
import sys
import tempfile
from pathlib import Path


def display_env(folder=None):
    enabled = fast = False
    if folder and not (folder / "state.json").is_symlink():
        try:
            state = json.loads((folder / "state.json").read_bytes())
            enabled = state.get("adaptive") is True
            fast = state.get("fast_display") is True
        except (OSError, ValueError, AttributeError):
            pass
    if enabled or os.getenv("DOBI_SAVE_DISPLAY") == "adaptive":
        if os.getenv("TOKEN_USE_HARNESS_RAW") or os.getenv("DOBI_SAVE_ADAPTIVE") == "0":
            return {"DOBI_SAVE_DISPLAY": "raw"}
        # The bridge has an isolated HOME and no inherited TMPDIR. Resolve
        # the ranks directory here without forwarding the user's environment.
        cache = (os.getenv("TIKTOKEN_CACHE_DIR") or os.getenv("DATA_GYM_CACHE_DIR")
                 or str(Path(tempfile.gettempdir()) / "data-gym-cache"))
        result = {"DOBI_SAVE_DISPLAY": "adaptive"}
        if os.getenv("DOBI_SAVE_FAST", "1" if fast else "0") == "1":
            result["DOBI_SAVE_FAST"] = "1"
        if os.getenv("DOBI_SAVE_SESSION_RANKS") == "off":
            result["DOBI_SAVE_SESSION_RANKS"] = "off"
        if Path(cache).is_absolute():
            result["TIKTOKEN_CACHE_DIR"] = cache
        return result
    return {}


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


def label_style(folder):
    """Pass only an integer to the isolated host, never model text or paths."""
    if os.environ.get("DOBI_SAVE_AUTO") == "0":
        return 0
    try:
        path = folder / "prompt-auto.json"
        if folder.is_symlink() or path.is_symlink() or not path.is_file() or path.stat().st_size > 8192:
            return 0
        data = json.loads(path.read_bytes())
        style = data.get("labels") if isinstance(data, dict) and data.get("version") == 1 else 0
        return style if type(style) is int and style in (1, 2, 11, 12) else 0
    except (ValueError, OSError, RecursionError):
        return 0


def connect(node, host, folder, skips):
    if not (os.access(host, os.X_OK) and Path(host).is_file()):
        raise ValueError("Missing Code Mode host")
    bridge = subprocess.Popen(
        [node, folder / "bridge.cjs", host, json.dumps(skips), str(os.getpid()),
         str(label_style(folder.parent))],
        env={"PATH": os.defpath, "HOME": "/var/empty", **display_env(folder.parent)},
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
                "Dobi Save could not start. Using native Codex.",
                file=sys.stderr,
            )
    try:
        os.execve(cli, [cli, *args], env)
    finally:
        if bridge is not None:
            bridge.kill()
            bridge.wait()
