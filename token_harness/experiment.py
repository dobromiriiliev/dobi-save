"""Call two strategies and a shared grader. Only counters leave the runner."""


def run_pairs(cases, baseline, candidate, grade, *, trials=1):
    """Return run records for compare(). Callables are user-supplied and trusted.

    Each strategy returns (answer, list_of_request_counters). A deliberate []
    asserts zero calls. Raise on missing usage. The grader must return a bool.
    """
    if type(trials) is not int or trials < 1:
        raise ValueError("use a positive number of trials")
    strategies = [("baseline", baseline), ("candidate", candidate)]
    for trial in range(1, trials + 1):
        for index, (case, task) in enumerate(cases.items()):
            order = strategies if (trial + index) % 2 else strategies[::-1]
            for arm, solve in order:
                answer, calls = solve(task)
                if not isinstance(calls, list):
                    raise ValueError("return a list of measured requests")
                passed = grade(task, answer)
                if type(passed) is not bool:
                    raise ValueError("the grader must return a boolean")
                yield dict(
                    case=case,
                    trial=trial,
                    arm=arm,
                    passed=passed,
                    requests=calls,
                    no_calls=not calls,
                )
