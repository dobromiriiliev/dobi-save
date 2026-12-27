"""Choose among recorded effort policies without making calls or changing settings."""

import json
from collections import Counter, defaultdict
from pathlib import Path

from .compare import read_runs
from .usage import FIELDS, count, label


def _prefix(stats, previous, current):
    """Compare ordered opaque module IDs only within one run."""
    common = 0
    for left, right in zip(previous, current):
        if left != right:
            break
        common += 1
    stats["transitions"] += 1
    stats["shared_modules"] += common
    stats["prefix_breaks"] += int(common < len(previous))
    stats["unchanged_after_break"] += sum(
        a == b for a, b in zip(previous[common:], current[common:])
    )


def _measure(row, ids):
    calls = row["requests"]
    if not isinstance(calls, list) or row.get("no_calls", False) is not (not calls):
        raise ValueError(
            "supply requests and set no_calls true only for a known empty list"
        )
    if type(row["passed"]) is not bool:
        raise ValueError("expected a boolean passed")
    stats = Counter(passed=int(row["passed"]), calls=len(calls))
    previous = None
    for call in calls:
        required = {"id", *FIELDS}
        if not isinstance(call, dict) or not required <= call.keys() <= required | {
            "kind",
            "modules",
        }:
            raise ValueError("invalid request fields")
        rid = label(call["id"])
        if rid in ids:
            raise ValueError("repeated request ID")
        ids.add(rid)
        kind = call.get("kind", "untagged")
        if kind not in ("retry", "retrieval", "other", "untagged"):
            raise ValueError("unknown request kind")
        stats[f"{kind}_calls"] += 1
        for field in FIELDS:
            tokens = count(call[field])
            stats[field] += tokens
            if kind in ("retry", "retrieval"):
                stats[f"{kind}_{field}"] += tokens
        if "modules" in call:
            modules = call["modules"]
            if not isinstance(modules, list) or not modules:
                raise ValueError("expected an ordered nonempty list of module IDs")
            for module in modules:
                label(module)
            if previous is not None:
                _prefix(stats, previous, modules)
            previous = modules
        else:
            previous = None
    return stats


def _index(rows, baseline, ids):
    groups = defaultdict(lambda: defaultdict(dict))
    cases = {}
    required = {"case", "trial", "arm", "passed", "requests"}
    for index, row in enumerate(rows, 1):
        try:
            if not isinstance(row, dict) or not required <= row.keys() <= required | {
                "no_calls",
                "group",
            }:
                raise ValueError("invalid run fields")
            case, trial = label(row["case"]), count(row["trial"])
            group, arm = label(row.get("group", "all")), label(row["arm"])
            if cases.setdefault(case, group) != group:
                raise ValueError("a case cannot change groups")
            cell = groups[group][case, trial]
            if arm in cell:
                raise ValueError("duplicate arm for case and trial")
            cell[arm] = _measure(row, ids)
        except ValueError as exc:
            raise ValueError(f"record {index}: {exc}") from exc
    for cells in groups.values():
        names = next(iter(cells.values())).keys()
        if (
            len(names) < 2
            or baseline not in names
            or any(cell.keys() != names for cell in cells.values())
        ):
            raise ValueError(
                "match the baseline and each arm on every trial in a group"
            )
    if not groups:
        raise ValueError("no recorded trials")
    return groups, cases.keys()


def _summary(cells, arm, baseline, weights):
    totals = Counter()
    losses = gains = 0
    for cell in cells.values():
        totals.update(cell[arm])
        delta = cell[arm]["passed"] - cell[baseline]["passed"]
        losses += int(delta < 0)
        gains += int(delta > 0)

    def units(prefix=""):
        return sum(
            totals[prefix + field] * weight for field, weight in zip(FIELDS, weights)
        )

    total_units = units()
    processed = sum(totals[field] for field in FIELDS)
    return dict(
        **{field: totals[field] for field in FIELDS},
        calls=totals["calls"],
        passed=totals["passed"],
        lost_passes=losses,
        gained_passes=gains,
        processed=processed,
        excluding_reads=processed - totals["reads"],
        units=total_units,
        units_per_pass=total_units / totals["passed"] if totals["passed"] else None,
        untagged_calls=totals["untagged_calls"],
        retry_calls=totals["retry_calls"],
        retry_units=units("retry_"),
        retrieval_calls=totals["retrieval_calls"],
        retrieval_units=units("retrieval_"),
        prefix={
            k: totals[k]
            for k in (
                "transitions",
                "shared_modules",
                "prefix_breaks",
                "unchanged_after_break",
            )
        },
    )


def _evaluate(cells, baseline, weights, min_pairs):
    names = sorted(next(iter(cells.values())))
    summaries = {
        name: _summary(cells, name, baseline, weights or (1, 1, 0, 1)) for name in names
    }
    reference = summaries[baseline]
    for name, arm in summaries.items():
        if name == baseline:
            continue
        reasons = []
        if len(cells) < min_pairs:
            reasons.append("too few pairs")
        if reference["passed"] != len(cells) or arm["passed"] != len(cells):
            reasons.append("failed quality checks")
        if arm["units"] >= reference["units"]:
            reasons.append("no reduction in units")
        if weights is None and arm["processed"] > reference["processed"]:
            reasons.append("more processed tokens")
        arm["blocked_by"] = reasons
    return {"pairs": len(cells), "arms": summaries}


def budget(rows, *, baseline="baseline", weights=None, min_pairs=2, holdout=None):
    """Select per group on calibration data. Never retune on held-out cases."""
    label(baseline)
    if count(min_pairs) == 0:
        raise ValueError("min_pairs must be positive")
    if weights is not None:
        weights = tuple(count(w) for w in weights)
        if len(weights) != 4 or not any(weights):
            raise ValueError(
                "supply four nonnegative weights with at least one positive"
            )
    ids = set()
    groups, cases = _index(rows, baseline, ids)
    if holdout is not None:
        checks, check_cases = _index(holdout, baseline, ids)
        if groups.keys() != checks.keys() or cases & check_cases:
            raise ValueError("holdout needs the same groups and disjoint cases")
    result = {}
    for group, cells in sorted(groups.items()):
        report = _evaluate(cells, baseline, weights, min_pairs)
        arms = report["arms"]
        candidates = [
            (s["units"], s["processed"], name)
            for name, s in arms.items()
            if name != baseline and not s["blocked_by"]
        ]
        chosen = min(candidates)[2] if candidates else None
        report["calibration_choice"] = chosen
        if holdout is not None:
            check = _evaluate(checks[group], baseline, weights, min_pairs)
            if chosen and chosen not in check["arms"]:
                raise ValueError("holdout is missing the selected arm")
            if chosen and check["arms"][chosen]["blocked_by"]:
                chosen = None
            report["holdout"] = check
        report["recommendation"] = chosen
        result[group] = report
    return dict(
        baseline=baseline,
        min_pairs=min_pairs,
        groups=result,
        weights=dict(zip(FIELDS, weights)) if weights else None,
        accepted=all(g["recommendation"] is not None for g in result.values()),
    )


def _run(args):
    def load(path):
        with path.open(encoding="utf-8") as stream:
            yield from read_runs(stream)

    result = budget(
        load(args.file),
        baseline=args.baseline,
        min_pairs=args.min_pairs,
        weights=args.weights,
        holdout=load(args.holdout) if args.holdout else None,
    )
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        mode = "weighted units" if args.weights else "tokens excluding reads"
        print(f"Offline comparison in {mode}. No settings changed.")
        for group, report in result["groups"].items():
            print(f"{group}: {report['recommendation'] or 'BLOCKED'}")
            if (
                args.holdout
                and report["calibration_choice"]
                and not report["recommendation"]
            ):
                print(f"  {report['calibration_choice']} failed holdout checks")
            for stage, data in (
                ("calibration", report),
                ("holdout", report.get("holdout")),
            ):
                if data:
                    for name, arm in data["arms"].items():
                        reasons = ", ".join(arm.get("blocked_by", []))
                        print(
                            f"  {stage} {name}  {arm['passed']}/{data['pairs']} passed"
                            f"  {arm['units']} units  {arm['processed']} processed"
                            f"  {arm['calls']} calls  {reasons}".rstrip()
                        )
    return 0 if result["accepted"] else 1


def add_commands(subparsers):
    parser = subparsers.add_parser(
        "budget", help="compare recorded effort policies offline"
    )
    parser.add_argument("file", type=Path, help="matched calibration runs in JSONL")
    parser.add_argument("--baseline", default="baseline", help="reference arm")
    parser.add_argument(
        "--min-pairs", type=int, default=2, help="per group and split (default 2)"
    )
    parser.add_argument(
        "--weights",
        type=int,
        nargs=4,
        metavar=tuple(f.upper() for f in FIELDS),
        help="use integer weights instead of the default two token checks",
    )
    parser.add_argument(
        "--holdout", type=Path, help="validate choices on disjoint cases"
    )
    parser.add_argument(
        "--json", action="store_true", help="include request and prefix diagnostics"
    )
    parser.set_defaults(handler=_run)
