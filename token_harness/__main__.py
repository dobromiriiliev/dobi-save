"""Shorten repeated shell output in Codex and Claude Code. Basic edition."""

import sys

VERSION = "Dobi Save 0.34.0 basic"
FULL = "https://dobilearn.com/save"
# Commands of the full edition. Asking for one says where it is.
MEMBERS = (
    "setup", "desktop", "codex", "adaptive", "adaptive-claude", "display-helper", "ollama",
    "local", "chat", "once", "memory", "retrieve", "focus", "budget", "mcp-meter",
    "compare", "excerpt", "probe",
)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] and argv[0] in MEMBERS:
        print(
            f"“{argv[0]}” comes with the full edition of Dobi Save for members of Dobi Learn: {FULL}",
            file=sys.stderr,
        )
        return 2
    import argparse
    import json
    from pathlib import Path

    from .installer import ACTIONS, add_commands, manage

    cli = argparse.ArgumentParser(
        prog="dobi-save",
        description=__doc__,
        epilog=f"One-step setup, faster hooks, the Codex display and lookups come with the full edition: {FULL}",
    )
    cli.add_argument("--version", action="version", version=VERSION)
    commands = cli.add_subparsers(dest="cmd", required=True)
    add_commands(commands)
    commands.add_parser("demo", help="preview compression on synthetic logs without installing")
    batch = commands.add_parser("audit", help="measure potential output savings on local text files")
    batch.add_argument("files", type=Path, nargs="+")
    batch.add_argument("--jobs", type=int, choices=range(1, 9), default=1, help="parallel files to process (default 1)")
    batch.add_argument("--json", action="store_true", help="emit byte counts in input order")
    args = cli.parse_args(argv)
    try:
        if args.cmd == "demo":
            from .demo import demo

            demo()
            return 0
        if args.cmd == "audit":
            from .audit import audit

            result = audit(args.files, args.jobs)
            if args.json:
                print(json.dumps(result, indent=2))
            else:
                print("UTF-8 bytes before client formatting, in input order")
                for row in result["files"]:
                    print(f"File {row['index']}: {row['before']:,} -> {row['after']:,}")
                print(f"Total: {result['before']:,} -> {result['after']:,} ({result['saved']:,} saved)")
            return 0
        if args.cmd in ACTIONS:
            return manage(args)
    except (ValueError, OSError) as exc:
        cli.error(str(exc))


if __name__ == "__main__":
    sys.exit(main())
