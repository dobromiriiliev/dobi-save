"""A fully synthetic end-to-end example. Run with python -m examples.paired."""

import json
from itertools import count

from token_harness import compare, request, run_pairs

sequence = count()


def simulated_call(fresh):
    # Real strategies should return final request usage from their own clients.
    return request(f"e{next(sequence)}", fresh=fresh, writes=0, reads=300, output=10)


def baseline(task):
    return str(sum(task)), [simulated_call(120), simulated_call(40)]


def candidate(task):
    return str(sum(task)), [simulated_call(90)]


def grade(task, answer):
    return answer == str(sum(task))


if __name__ == "__main__":
    tasks = {"small": (4, 7), "negative": (3, -10)}
    runs = list(run_pairs(tasks, baseline, candidate, grade, trials=2))
    print(json.dumps(compare(runs, min_pairs=4, min_reduction=10), indent=2))
