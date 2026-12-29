"""Export only anonymous telemetry and per-item grades from a complete run."""

import csv
import json
from pathlib import Path

from score import ids, selected


def export():
    sessions = []
    grades = []
    for uid in ids():
        row = json.loads(Path(f"private/{uid}.json").read_bytes())
        outcomes = json.loads(Path(f"private/{uid}.score").read_bytes())
        assert len(outcomes) == 10
        i = row["batch"]
        assert uid == f"{row['client']}-{i:03}-{row['opt']}"
        base = dict(
            client={"cx": "Codex", "cl": "Claude Code"}[row["client"]],
            arm=("clean", "v0.32.0")[row["opt"]],
            batch=i,
        )
        assert 0 <= row["cached"] <= row["input"] and row["write"] == 0
        for j, (task, status, digest) in enumerate(outcomes):
            assert task == selected[i * 10 + j]["id"]
            grades.append(
                dict(
                    **base,
                    position=j + 1,
                    problem=task,
                    status=status,
                    expression_sha256=digest,
                )
            )
        fields = {
            k: row[k] for k in ("input", "cached", "output", "tools", "hooks", "model")
        }
        sessions.append(
            dict(
                **base,
                order=1 + (row["opt"] != i % 2),
                **fields,
                total=row["input"] + row["output"],
                seconds=round(row["elapsed"], 6),
                passed=sum(x[1] == "pass" for x in outcomes),
            )
        )
    (Path(__file__).parent / "timeouts.csv").write_bytes(
        Path("private/timeouts.csv").read_bytes()
    )
    for file, rows in [("sessions.csv", sessions), ("grades.csv", grades)]:
        with (Path(__file__).parent / file).open("w", newline="") as f:
            w = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)


if __name__ == "__main__":
    export()
