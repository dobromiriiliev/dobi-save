"""Validate a paired experiment, retain failures and evaluate a release rule."""

import json
from collections import Counter
from math import isfinite

from .usage import FIELDS, count, label

ARMS = ("baseline", "candidate")
METRICS = ("excluding_reads", "processed")


def _unique(fields):
    data = {}
    for name, value in fields:
        if name in data:
            raise ValueError("duplicate JSON field")
        data[name] = value
    return data


def read_runs(lines):
    """Parse JSON Lines without echoing potentially sensitive input on errors."""
    for number, line in enumerate(lines, 1):
        if line.strip():
            try:
                yield json.loads(line, object_pairs_hook=_unique)
            except (ValueError, RecursionError) as exc:
                raise ValueError(
                    f"invalid JSON or duplicate field on line {number}"
                ) from exc


def _index(rows):
    pairs, ids = {}, set()
    for index, row in enumerate(rows, 1):
        try:
            required = {"case", "trial", "arm", "passed", "requests"}
            if not isinstance(row, dict) or set(row) not in (
                required,
                required | {"no_calls"},
            ):
                raise ValueError("unexpected or missing run fields")
            key = (label(row["case"]), count(row["trial"]))
            arm = row["arm"]
            if arm not in ARMS or type(row["passed"]) is not bool:
                raise ValueError("expected baseline or candidate and a boolean passed")
            pair = pairs.setdefault(key, {})
            if arm in pair:
                raise ValueError("duplicate arm for case and trial")
            calls = row["requests"]
            if not isinstance(calls, list):
                raise ValueError("requests must be a list")
            if row.get("no_calls", False) is not (len(calls) == 0):
                raise ValueError("set no_calls true only for a known empty list")
            totals = Counter({field: 0 for field in FIELDS})
            for call in calls:
                if not isinstance(call, dict) or set(call) != {"id", *FIELDS}:
                    raise ValueError(
                        "expected only id, fresh, writes, reads and output"
                    )
                rid = label(call["id"])
                if rid in ids:
                    raise ValueError("repeated request ID")
                ids.add(rid)
                for field in FIELDS:
                    totals[field] += count(call[field])
            totals["excluding_reads"] = (
                totals["fresh"] + totals["writes"] + totals["output"]
            )
            totals["processed"] = totals["excluding_reads"] + totals["reads"]
            totals["calls"] = len(calls)
            totals["passed"] = int(row["passed"])
            pair[arm] = totals
        except ValueError as exc:
            raise ValueError(f"record {index}: {exc}") from exc
    if not pairs or any(len(p) != 2 for p in pairs.values()):
        raise ValueError("supply complete baseline and candidate pairs")
    return pairs


def _percent(before, after):
    return 100 * (before - after) / before if before else None


def compare(rows, *, metric="excluding_reads", min_reduction=0, min_pairs=1):
    """Compare totals across all pairs. A failed check in either arm blocks a pass."""
    if metric not in METRICS or count(min_pairs) < 1:
        raise ValueError("unknown metric or nonpositive minimum pair count")
    if (
        type(min_reduction) not in (float, int)
        or not 0 <= min_reduction <= 100
        or not isfinite(min_reduction)
    ):
        raise ValueError("minimum reduction must be between 0 and 100 percent")
    pairs = _index(rows)
    totals = {arm: Counter() for arm in ARMS}
    details = []
    for (case, trial), pair in sorted(pairs.items()):
        for arm in ARMS:
            totals[arm].update(pair[arm])
        a, b = (pair[arm] for arm in ARMS)
        details.append(
            dict(
                case=case,
                trial=trial,
                baseline=a[metric],
                candidate=b[metric],
                delta=b[metric] - a[metric],
                baseline_passed=bool(a["passed"]),
                candidate_passed=bool(b["passed"]),
            )
        )
    reductions = {
        m: _percent(totals["baseline"][m], totals["candidate"][m]) for m in METRICS
    }
    reasons = []
    for arm in ARMS:
        if totals[arm]["passed"] != len(pairs):
            reasons.append(f"{arm} has failed quality checks")
    if len(pairs) < min_pairs:
        reasons.append("too few pairs")
    if reductions[metric] is None:
        reasons.append("zero baseline for selected metric")
    elif reductions[metric] < min_reduction:
        reasons.append("reduction below target")
    return dict(
        pairs=len(pairs),
        metric=metric,
        min_reduction=min_reduction,
        min_pairs=min_pairs,
        totals={arm: dict(v) for arm, v in totals.items()},
        reduction_pct=reductions,
        details=details,
        accepted=not reasons,
        reasons=reasons,
    )
