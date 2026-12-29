"""Recompute totals, paired changes and bootstrap intervals. No model or network."""

import csv
import json
import random
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def rows(name):
    with (ROOT / name).open(newline="") as f:
        return list(csv.DictReader(f))


def read():
    manifest = {
        (int(x["batch"]), int(x["position"])): x["problem"]
        for x in rows("manifest.csv")
    }
    assert len(manifest) == len(set(manifest.values())) == 1000
    sessions = {}
    for r in rows("sessions.csv"):
        idx = (r["client"], r["arm"], int(r["batch"]))
        assert idx not in sessions
        for key in [
            "order",
            "batch",
            "total",
            "input",
            "output",
            "cached",
            "tools",
            "hooks",
            "passed",
        ]:
            r[key] = int(r[key])
        r["seconds"] = float(r["seconds"])
        assert r["seconds"] > 0 and r["total"] == r["input"] + r["output"]
        assert 0 <= r["cached"] <= r["input"]
        assert r["order"] == 1 + ((r["arm"] == "v0.32.0") != (r["batch"] % 2))
        r["uncached"] = r["input"] - r["cached"]
        r["api_usd"] = (
            (8 * r["uncached"] + 0.40 * r["cached"] + 40 * r["output"]) / 1e6
            if r["client"] == "Codex"
            else 0
        )
        r["grades"] = {}
        sessions[idx] = r
    assert len(sessions) == 400
    for g in rows("grades.csv"):
        b, j = int(g["batch"]), int(g["position"])
        row = sessions[g["client"], g["arm"], b]
        assert manifest[b, j] == g["problem"] and j not in row["grades"]
        row["grades"][j] = g["status"] == "pass"
    for r in sessions.values():
        assert len(r["grades"]) == 10 and sum(r["grades"].values()) == r["passed"]
    for r in sessions.values():
        r["timeouts"] = 0
        r["lost"] = 0
    for t in rows("timeouts.csv"):
        assert t["timeout_seconds"] in ("150", "600") and t["optimized"] in ("0", "1")
        r = sessions[
            t["client"], ("clean", "v0.32.0")[int(t["optimized"])], int(t["batch"])
        ]
        r["timeouts"] += 1
        r["lost"] += int(t["timeout_seconds"])
    for r in sessions.values():
        r["first_passed"] = 0 if r["timeouts"] or r["seconds"] > 150 else r["passed"]
        r["including_timeouts"] = r["seconds"] + r["lost"]
    return sessions


def quantile(xs, q):
    vals = sorted(xs)
    pos = (len(vals) - 1) * q
    lo = int(pos)
    return vals[lo] + (pos - lo) * (vals[min(lo + 1, len(vals) - 1)] - vals[lo])


def stats(group):
    out = {
        k: sum(x[k] for x in group)
        for k in (
            "total",
            "input",
            "cached",
            "uncached",
            "output",
            "seconds",
            "passed",
            "api_usd",
            "tools",
            "timeouts",
            "first_passed",
            "including_timeouts",
        )
    }
    out.update(
        median=statistics.median(x["seconds"] for x in group),
        p95=quantile([x["seconds"] for x in group], 0.95),
        tokens_per_pass=out["total"] / out["passed"],
    )
    return out


def summarize(sessions, client):
    a, b = (
        [sessions[client, arm, i] for i in range(100)] for arm in ("clean", "v0.32.0")
    )
    out = {"clean": stats(a), "v0.32.0": stats(b)}
    out["pairs"] = {
        "lower_" + k: sum(y[k] < x[k] for x, y in zip(a, b))
        for k in ("total", "seconds", "output")
    }
    grades = [
        (x["grades"][j], y["grades"][j]) for x, y in zip(a, b) for j in range(1, 11)
    ]
    for key, state in zip(
        ["both", "clean_only", "optimized_only", "neither"],
        [(1, 1), (1, 0), (0, 1), (0, 0)],
    ):
        out["pairs"][key] = grades.count(state)
    # Resample whole pairs to preserve dependence between problems in one session.
    rng = random.Random(320)
    metrics = ["total", "seconds", "passed", "first_passed", "including_timeouts"] + (
        ["api_usd"] if client == "Codex" else []
    )
    diffs = {k: [] for k in metrics}

    def change(k, x, y):
        return (y - x) / 10 if k in ("passed", "first_passed") else 100 * (y / x - 1)

    for _ in range(10000):
        idx = rng.choices(range(100), k=100)
        for k in metrics:
            diffs[k].append(
                change(k, sum(a[i][k] for i in idx), sum(b[i][k] for i in idx))
            )
    out["changes"] = {
        k: dict(
            value=change(k, out["clean"][k], out["v0.32.0"][k]),
            low=quantile(v, 0.025),
            high=quantile(v, 0.975),
        )
        for k, v in diffs.items()
    }
    return out


if __name__ == "__main__":
    data = read()
    print(
        json.dumps({c: summarize(data, c) for c in ("Codex", "Claude Code")}, indent=2)
    )
