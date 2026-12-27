"""Reproducible examples for the output filter. No profile or client needed."""

from .hook import compact

BLOCK = "queue poll\nno worker available\nretry in 1s\n"
FAILURE = "ERROR worker 17 offline\n"


def examples():
    yield "Repeated block", BLOCK * 120 + FAILURE
    yield (
        "One changed retry",
        BLOCK * 60 + "WARNING retry delayed\n" + BLOCK * 60 + FAILURE,
    )
    yield "Single line", "worker waiting for the next item\n" * 300 + "failed item 17"
    yield (
        "Directory",
        "".join(f"packages/workers/queue/tasks/job_{i}.py\n" for i in range(180)),
    )
    yield (
        "Numbered source",
        "".join(f"{i:6d}\t    yield items[{i}]\n" for i in range(1, 121)),
    )
    yield (
        "Embedded paths",
        "".join(
            f"worker {i} opened /workspace/projects/sample/src/module_{i}.py\n"
            for i in range(100)
        ),
    )
    part = "".join(f"worker {i} waiting on queue\n" for i in range(30))
    yield "Repeated excerpt", part + "worker state changed\n" + part
    yield (
        "Distinct messages",
        "".join(f"processed item {i} on queue {i % 3}\n" for i in range(250)),
    )


def demo():
    print("Synthetic shell text in UTF-8 bytes, before client-specific formatting")
    print(f"{'Example':22s} {'Before':>8s} {'After':>8s} {'Saved':>8s}")
    for name, text in examples():
        before, after = len(text.encode()), len(compact(text).encode())
        print(f"{name:22s} {before:8d} {after:8d} {1 - after / before:8.1%}")
    print("\nRepeated block result")
    print(compact(BLOCK * 120 + FAILURE), end="")
