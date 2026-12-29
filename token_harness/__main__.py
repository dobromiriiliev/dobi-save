"""Optimize shell context in Codex and Claude Code or compare recorded runs offline."""

import argparse
import json
import sys
from pathlib import Path

from . import compare, excerpt, probe, read_runs
from .audit import audit
from .compare import ARMS, METRICS
from .demo import demo
from .installer import ACTIONS, add_commands, manage


def report(data):
    print(f"{data['pairs']} matched pairs   Metric: {data['metric']}")
    print(f"{'':18s} {'Baseline':>12} {'Candidate':>12}")
    for key in ("passed", "calls", "fresh", "writes", "reads", "output", *METRICS):
        values = " ".join(f"{data['totals'][arm][key]:12,d}" for arm in ARMS)
        print(f"{key:18s} {values}")
    for key, value in data["reduction_pct"].items():
        pct = "undefined" if value is None else f"{value:+.2f}%"
        print(f"Reduction ({key}): {pct}")
    print("Per pair (candidate minus baseline):")
    for row in data["details"]:
        failed = [arm for arm in ARMS if not row[f"{arm}_passed"]]
        note = "  failed: " + ", ".join(failed) if failed else ""
        print(f"  {row['case']} #{row['trial']}  {row['delta']:+,d}{note}")
    print("PASS" if data["accepted"] else "BLOCKED: " + ", ".join(data["reasons"]))


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["adaptive-claude"]:
        from .integer_check import launch as checked
        return checked(argv[1:])
    if argv[:1] == ["adaptive"]:
        from .adaptive import main as choose
        return choose(argv[1:])
    if argv[:1] == ["codex"]:
        from .launcher import main as launch

        return launch(argv[1:])
    cli = argparse.ArgumentParser(prog="dobi-save", description=__doc__)
    cli.add_argument("--version", action="version", version="Dobi Save 0.31.0")
    commands = cli.add_subparsers(dest="cmd", required=True)
    add_commands(commands)
    from . import budget, desktop, focus, local, mcp_meter, memory, ollama_setup, retrieve

    budget.add_commands(commands)
    mcp_meter.add_commands(commands)
    focus.add_commands(commands)
    local.add_commands(commands)
    memory.add_commands(commands)
    ollama_setup.add_commands(commands)
    retrieve.add_commands(commands)
    desktop.command(commands)
    commands.add_parser("codex", help="start Codex with automatic Code Mode displays")
    commands.add_parser(
        "display-helper", help="print optional Code Mode display source for review"
    )
    commands.add_parser(
        "demo", help="preview compression on synthetic logs without installing"
    )
    batch = commands.add_parser(
        "audit", help="measure potential output savings on local text files"
    )
    batch.add_argument("files", type=Path, nargs="+")
    batch.add_argument(
        "--jobs",
        type=int,
        choices=range(1, 9),
        default=1,
        help="parallel files to process (default 1)",
    )
    batch.add_argument(
        "--json", action="store_true", help="emit byte counts in input order"
    )
    check = commands.add_parser(
        "compare", help="compare matched runs from a JSONL file"
    )
    check.add_argument("file", type=Path)
    check.add_argument("--metric", choices=METRICS, default=METRICS[0])
    check.add_argument(
        "--min-reduction", type=float, default=0, help="percent, e.g. 5 for 5%%"
    )
    check.add_argument("--min-pairs", type=int, default=1)
    check.add_argument("--json", action="store_true", help="emit one JSON report")
    for name, help_text in (
        ("excerpt", "print numbered matching windows"),
        ("probe", "measure bytes and check required literals"),
    ):
        parser = commands.add_parser(name, help=help_text)
        parser.add_argument("file", type=Path)
        parser.add_argument(
            "--term", action="append", required=True, help="repeat for OR matching"
        )
        parser.add_argument(
            "--radius", type=int, default=1, help="neighboring lines on each side"
        )
        parser.add_argument(
            "--limit-bytes", type=int, default=4096, help="output budget in UTF-8 bytes"
        )
        if name == "probe":
            parser.add_argument(
                "--require",
                action="append",
                required=True,
                help="exact case-sensitive substring, repeat for every check",
            )
    args = cli.parse_args(argv)
    try:
        if hasattr(args, "handler"):
            return args.handler(args)
        if args.cmd == "desktop":
            return desktop.manage(args)
        if args.cmd == "display-helper":
            from importlib.resources import files

            sys.stdout.write(
                (files("token_harness") / "display.js").read_text(encoding="utf-8")
            )
            return 0
        if args.cmd == "audit":
            result = audit(args.files, args.jobs)
            if args.json:
                print(json.dumps(result, indent=2))
            else:
                print("UTF-8 bytes before client formatting, in input order")
                for row in result["files"]:
                    print(f"File {row['index']}: {row['before']:,} -> {row['after']:,}")
                print(
                    f"Total: {result['before']:,} -> {result['after']:,} ({result['saved']:,} saved)"
                )
            return 0
        if args.cmd == "demo":
            demo()
            return 0
        if args.cmd in ACTIONS:
            return manage(args)
        if args.cmd == "compare":
            with args.file.open(encoding="utf-8") as stream:
                result = compare(
                    read_runs(stream),
                    metric=args.metric,
                    min_reduction=args.min_reduction,
                    min_pairs=args.min_pairs,
                )
            if args.json:
                print(json.dumps(result, indent=2))
            else:
                report(result)
            return 0 if result["accepted"] else 1
        text = args.file.read_bytes().decode("utf-8")
        options = dict(radius=args.radius, limit_bytes=args.limit_bytes)
        if args.cmd == "excerpt":
            sys.stdout.buffer.write(excerpt(text, args.term, **options).encode("utf-8"))
            return 0
        result = probe(text, args.term, args.require, **options)
        print(json.dumps({"unit": "UTF-8 bytes", **result}))
        return 0 if result["passed"] else 1
    except (ValueError, OSError) as exc:
        cli.error(str(exc))


if __name__ == "__main__":
    sys.exit(main())
