"""Start a private Codex app-server with automatic Code Mode displays."""

import json
import os
import platform
import selectors
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from contextlib import ExitStack, contextmanager
from importlib.resources import files
from pathlib import Path

from .desktop_entry import label_style, display_env
from .installer import FOLDER, parse, profile, read, validate_skips

HELP = """Usage: dobi-save codex [exec] [Codex client options] [prompt]

Launch Codex with automatic display reuse for this invocation.
Requires macOS or Linux, Node 20+ and a Codex build with app-server
--code-mode-host, a matching codex-code-mode-host and --remote support.
Uses the current profile, exclusions and permissions. No install required.
For regular Codex, start codex directly. Use codex [exec] --help for flags.
"""




def exclusions():
    folder = profile("codex")[0] / FOLDER
    if folder.is_symlink():
        raise ValueError(f"Refusing linked directory at {folder}")
    path = folder / "state.json"
    state = parse(read(path), path)
    if state.get("session_reuse", True) is not True or state.get("code_mode_disabled"):
        raise ValueError(
            "Code Mode or session reuse disabled in this profile. Start codex directly."
        )
    return validate_skips(state.get("skip_commands", []))


def executable(name):
    path = shutil.which(name)
    if not path and sys.platform == "darwin" and name == "codex":
        for candidate in (
            "/Applications/ChatGPT.app/Contents/Resources/codex-cli/bin/codex",
            "/Applications/Codex.app/Contents/Resources/codex",
        ):
            if Path(candidate).is_file() and os.access(candidate, os.X_OK):
                return Path(candidate)
    if not path:
        raise ValueError(f"{name} is required on PATH")
    return Path(path).absolute()


def native_host(cli):
    """Use a companion shipped alongside this CLI. Never search the project."""
    override = os.environ.get("TUH_CODEX_HOST")
    if override:
        host = Path(override).expanduser()
        if not host.is_absolute() or not host.is_file() or not os.access(host, os.X_OK):
            raise ValueError("TUH_CODEX_HOST must be an absolute executable path")
        return host
    folder = cli.resolve().parent
    name = "codex-code-mode-host"
    candidates = [folder / name, folder / "codex-resources" / name]
    if folder.parts[-3:] == ("CodexCLI.app", "Contents", "MacOS"):
        candidates.append(folder.parents[2] / "bin" / name)
    if cli.resolve().name == "codex.js" and folder.name == "bin":
        root = folder.parent
        arch = {"x86_64": "x64", "aarch64": "arm64"}.get(
            platform.machine(), platform.machine()
        )
        target = "codex-" + sys.platform + "-" + arch
        for vendor in (
            root / "vendor",
            root / "node_modules" / "@openai" / target / "vendor",
            root.parent / target / "vendor",
        ):
            candidates.extend(vendor.glob("*/bin/" + name))
            candidates.extend(vendor.glob("*/codex/" + name))
    for path in candidates:
        if path.is_file() and os.access(path, os.X_OK):
            return path
    raise ValueError(
        "Matching codex-code-mode-host missing. Check your Codex build or set TUH_CODEX_HOST."
    )


@contextmanager
def running(args, **kwargs):
    child = subprocess.Popen(args, **kwargs)
    try:
        yield child
    finally:
        if child.stdin is not None:
            child.stdin.close()
        if child.poll() is None:
            child.terminate()
        try:
            child.wait(timeout=4)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait()
        if child.stdout is not None:
            child.stdout.close()


def bridge_port(child):
    with selectors.DefaultSelector() as sel:
        sel.register(child.stdout, selectors.EVENT_READ)
        if not sel.select(10):
            raise ValueError("Timed out waiting for Code Mode bridge")
        port = child.stdout.readline().strip()
    if not port.isdigit() or not 0 < int(port) <= 65535:
        raise ValueError("Code Mode bridge failed to start. Check Node 20+.")
    return int(port)


def launch(args):
    if sys.platform not in ("linux", "darwin"):
        raise ValueError("Automatic Code Mode currently supports macOS and Linux")
    if any(
        arg.partition("=")[0]
        in ("--remote", "--remote-auth-token-env", "--code-mode-host")
        for arg in args
    ):
        raise ValueError("The launcher manages its private local connection")
    skip = exclusions()
    cli, node = executable("codex"), executable("node")
    host = native_host(cli)
    with ExitStack() as stack:
        root = Path(
            stack.enter_context(tempfile.TemporaryDirectory(prefix="tuh-", dir="/tmp"))
        )
        for name in ("bridge.cjs", "display.js", "automatic.js"):
            (root / name).write_bytes(
                files("token_harness").joinpath(name).read_bytes()
            )
        # Do not give the transport or native host the user's API environment.
        bridge = stack.enter_context(
            running(
                [node, root / "bridge.cjs", host, json.dumps(skip), "0",
                 str(label_style(profile("codex")[0] / FOLDER))],
                cwd=root,
                env={"HOME": str(root), "PATH": os.defpath, **display_env(profile("codex")[0] / FOLDER)},
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                start_new_session=True,
            )
        )
        address = f"http://127.0.0.1:{bridge_port(bridge)}"
        path = root / "server.sock"
        endpoint = "unix://" + str(path)
        server_env = dict(os.environ, TOKEN_USE_HARNESS_DISPLAY="1")
        # Keep local Code Mode source and results off configured HTTP proxies.
        for key in ("NO_PROXY", "no_proxy"):
            previous = os.getenv(key) or os.getenv(key.swapcase()) or ""
            server_env[key] = (previous + "," if previous else "") + "127.0.0.1"
        server = stack.enter_context(
            running(
                [
                    cli,
                    "app-server",
                    "--listen",
                    endpoint,
                    "--code-mode-host",
                    address,
                    "--enable",
                    "code_mode",
                    "--enable",
                    "code_mode_only",
                ],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                start_new_session=True,
                env=server_env,
            )
        )
        deadline = time.monotonic() + 15
        while not path.is_socket():
            if (
                server.poll() is not None
                or bridge.poll() is not None
                or time.monotonic() >= deadline
            ):
                raise ValueError(
                    "Could not start private Codex app-server. Check --code-mode-host support."
                )
            time.sleep(0.05)
        cmd = [cli]
        if args[:1] in (["exec"], ["e"]):
            cmd.append("exec")
            args = args[1:]
        client = stack.enter_context(running([*cmd, "--remote", endpoint, *args]))
        while client.poll() is None:
            if bridge.poll() is not None or server.poll() is not None:
                raise ValueError("Code Mode bridge or app-server stopped unexpectedly")
            try:
                client.wait(timeout=0.5)
            except subprocess.TimeoutExpired:
                continue
        return client.returncode


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if args in (["-h"], ["--help"]):
        print(HELP)
        return 0

    def interrupted(*_):
        raise KeyboardInterrupt

    handlers = {
        sig: signal.signal(sig, interrupted)
        for sig in (signal.SIGTERM, getattr(signal, "SIGHUP", None))
        if sig is not None
    }
    try:
        return launch(args)
    except (ValueError, OSError) as exc:
        print(f"dobi-save codex: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 130
    finally:
        for sig, handler in handlers.items():
            signal.signal(sig, handler)
