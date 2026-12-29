"""Build one expression repair per public Python problem. CPython 3.13 on macOS."""

import ast
import concurrent.futures
import gzip
import hashlib
import json
import random
import signal
import subprocess
import sys
import warnings
from pathlib import Path

warnings.simplefilter("ignore", SyntaxWarning)
ROOT = Path(__file__).resolve().parent
files = {
    "mbpp.jsonl": "ccf64ceae9c5403bf50a044cb6d505bfd2a2963ee58338ba268fd65beab92a9f",
    "HumanEval.jsonl.gz": "b796127e635a67f93fb35c04f4cb03cf06f38c8072ee7cee8833d7bee06979ef",
}


def trial(code):
    try:
        p = subprocess.run(
            [sys.executable, "-I", "-S", "-B", "-Wignore", ROOT / "guard.py"],
            input=code.encode(),
            cwd="/",
            env={"LANG": "en_US.UTF-8"},
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            timeout=3,
        )
        if p.returncode == -signal.SIGXCPU:
            return "cpu_timeout"
        if p.returncode == 0 and p.stderr.strip() == b"verified":
            return "pass"
        if p.stderr.startswith(b"failed "):
            return p.stderr.decode().strip().split()[1]
        return "guard_error"
    except subprocess.TimeoutExpired:
        return "timeout"


def fix(t, expr):
    # Only replace one AST node. Never append answer text to a program.
    if not expr or len(expr) > 300:
        return "missing"
    try:
        sub = ast.parse(expr, mode="eval").body
        for n in ast.walk(sub):
            if isinstance(n, (ast.NamedExpr, ast.Yield, ast.YieldFrom, ast.Await)):
                return "restricted"
            if isinstance(n, (ast.Name, ast.Attribute)):
                name = n.id if isinstance(n, ast.Name) else n.attr
                if (
                    name.startswith("_")
                    and name != "_"
                    or name
                    in "quit exit eval exec compile open globals locals getattr setattr delattr vars breakpoint help input type object super sys os ctypes importlib builtins".split()
                ):
                    return "restricted"
            if (
                isinstance(n, ast.Constant)
                and isinstance(n.value, int)
                and abs(n.value) > 10**10
            ):
                return "restricted"

        class Replace(ast.NodeTransformer):
            def visit_Name(self, node):
                return sub if node.id == "__FIX__" else node

        tree = Replace().visit(ast.parse(t["source"]))
        code = ast.unparse(tree) + "\n" + t["tests"]
        compile(code, "<task>", "exec")
    except (SyntaxError, ValueError, TypeError, RecursionError):
        return "syntax"
    return trial(code)


def make(x):
    human = "canonical_solution" in x
    if human:
        code = x["prompt"] + x["canonical_solution"]
        tests = x["test"] + "\ncheck(" + x["entry_point"] + ")"
        title = "Meet the function docstring."
        key = x["task_id"]
    else:
        code = x["code"]
        tests = x["test_setup_code"] + "\n" + "\n".join(x["test_list"])
        title = x["text"].strip() + " Example: " + x["test_list"][0]
        key = "MBPP/" + str(x["task_id"])
    try:
        tree = ast.parse(code)
        compile(tests, "<tests>", "exec")
    except (ValueError, SyntaxError):
        return
    choices = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.Return, ast.Assign, ast.AugAssign)):
            v = node.value
        elif isinstance(node, (ast.If, ast.While)):
            v = node.test
        elif isinstance(node, ast.For):
            v = node.iter
        else:
            continue
        if (
            isinstance(v, (ast.expr,))
            and not isinstance(v, (ast.Constant, ast.Name))
            and 3 <= len(ast.unparse(v)) <= 115
        ):
            choices.append((node, v))
    if not choices:
        return
    # Prefer short, nontrivial expressions.
    random.Random(key).shuffle(choices)
    for node, v in sorted(choices, key=lambda z: not 6 <= len(ast.unparse(z[1])) <= 65)[
        :3
    ]:
        attr = (
            "iter"
            if isinstance(node, ast.For)
            else "test"
            if isinstance(node, (ast.If, ast.While))
            else "value"
        )
        setattr(node, attr, ast.Name(id="__FIX__", ctx=ast.Load()))
        src = ast.unparse(tree)
        setattr(node, attr, v)
        if len(src) + len(title) > 1700 or src.count("__FIX__") != 1:
            continue
        t = dict(id=key, title=title, source=src, tests=tests, answer=ast.unparse(v))
        if fix(t, t["answer"]) != "pass":
            continue
        if trial(src + "\n" + tests) == "NameError":
            return t


def load():
    rows = []
    for name, h in files.items():
        p = Path("inputs") / name
        assert hashlib.sha256(p.read_bytes()).hexdigest() == h
        with gzip.open(p) if name.endswith(".gz") else p.open("rb") as f:
            rows.extend(map(json.loads, f))
    random.Random(3201000).shuffle(rows)
    return rows


if __name__ == "__main__":
    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        tasks = [t for t in pool.map(make, load()) if t]
    print(len(tasks), len({x["source"] for x in tasks}), flush=True)
    Path("private/valid.json").write_text(json.dumps(tasks))
