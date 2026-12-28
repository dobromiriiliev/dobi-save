"""Opt-in checks for explicitly requested unary integer examples. Never run project code."""

import ast
import json
import operator
import os
import re
import shlex
import sys
from pathlib import Path

BINARY = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
          ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod}
COMPARE = {ast.Lt: operator.lt, ast.Gt: operator.gt, ast.LtE: operator.le,
           ast.GtE: operator.ge, ast.Eq: operator.eq, ast.NotEq: operator.ne}


def bounded(n):
    if type(n) is not int or n.bit_length() > 63:
        raise ValueError
    return n


def calculate(source, name, values):
    tree = ast.parse(source)
    fn, = tree.body
    if not isinstance(fn, ast.FunctionDef) or fn.name != name or fn.decorator_list:
        raise ValueError
    a = fn.args
    arg, = a.args
    if (a.vararg or a.kwarg or a.defaults or a.kwonlyargs or a.posonlyargs
            or arg.annotation or fn.returns or getattr(fn, "type_params", None)):
        raise ValueError
    if len(list(ast.walk(tree))) > 128:
        raise ValueError
    allowed = (ast.Module, ast.FunctionDef, ast.arguments, ast.arg, ast.Assign,
               ast.AugAssign, ast.If, ast.Return, ast.Name, ast.Store, ast.Load,
               ast.Constant, ast.Compare, ast.BinOp, ast.UnaryOp, ast.USub, ast.UAdd,
               *BINARY, *COMPARE)
    if any(not isinstance(n, allowed) for n in ast.walk(tree)):
        raise ValueError

    def run(value):
        scope = {arg.arg: bounded(value)}

        def expr(x):
            if isinstance(x, ast.Name):
                return scope[x.id]
            if isinstance(x, ast.Constant):
                return bounded(x.value)
            if isinstance(x, ast.UnaryOp):
                n = expr(x.operand)
                return bounded(-n if isinstance(x.op, ast.USub) else n)
            if isinstance(x, ast.BinOp):
                return bounded(BINARY[type(x.op)](expr(x.left), expr(x.right)))
            raise ValueError

        def block(stmts):
            for s in stmts:
                if isinstance(s, ast.Assign):
                    target, = s.targets
                    scope[target.id] = expr(s.value)
                elif isinstance(s, ast.AugAssign):
                    k = s.target.id
                    scope[k] = bounded(BINARY[type(s.op)](scope[k], expr(s.value)))
                elif isinstance(s, ast.If) and isinstance(s.test, ast.Compare):
                    op, = s.test.ops
                    rhs, = s.test.comparators
                    ok = COMPARE[type(op)](expr(s.test.left), expr(rhs))
                    result = block(s.body if ok else s.orelse)
                    if result is not None:
                        return result
                elif isinstance(s, ast.Return):
                    return expr(s.value)
                else:
                    raise ValueError
        return bounded(block(fn.body))
    return [run(v) for v in values]


def request(prompt):
    if len(prompt) > 8192:
        return
    files = re.findall(r"\bcat +([\w.-]+\.py)\b", prompt)
    matches = re.findall(r"\b([A-Za-z_]\w*) +(?:returns?|outputs?) +(?:for|with) +"
                         r"(?:the +)?(?:arguments|inputs|values) *:? *"
                         r"(-?\d{1,12}(?: *, *-?\d{1,12}){1,15})(?![\d.]| *, *-?\d)", prompt)
    if len(files) == len(matches) == 1:
        name, numbers = matches[0]
        return [files[0], name, [int(v) for v in numbers.split(",")]]


def check(event, spec):
    file, name, values = json.loads(spec)
    if (event.get("hook_event_name") != "PostToolUse" or event.get("tool_name") != "Bash"
            or event.get("agent_id") or event.get("subagent_id") or not 1 <= len(values) <= 16
            or not re.fullmatch(r"[\w.-]+\.py", file) or not re.fullmatch(r"[A-Za-z_]\w*", name)):
        return
    args = event["tool_input"]
    if args.get("command") != "cat " + file or args.get("run_in_background"):
        return
    response = event["tool_response"]
    if any(response.get(k) for k in ("stderr", "exit_code", "isImage", "interrupted",
                                    "timed_out", "backgroundTaskId", "session_id", "truncated")):
        return
    source = response["stdout"]
    if len(source) > 8192:
        return
    results = calculate(source, name, values)
    msg = ("Checked integer returns of " + name + " in requested order: "
           + " ".join(map(str, results)) + ". Follow the requested output format exactly.")
    return {"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": msg}}


def launch(argv):
    """Start a fresh Claude Code print session with one adaptive hook."""
    tokenizer, *args = argv
    if args.count("-p") != 1 or any(x.split("=")[0] in ("--settings","--setting-sources") for x in args):
        raise SystemExit("Use adaptive-claude TOKENIZER -p PROMPT [options] with isolated settings")
    prompt = args[args.index("-p")+1]
    cmd = [sys.executable, "-I", "-B", str(Path(sys.argv[0]).resolve()),
           "adaptive", "claude", str(Path(tokenizer).resolve())]
    spec = request(prompt)
    if spec:
        cmd.append(json.dumps(spec, separators=(",", ":")))
    setting = {"hooks":{"PostToolUse":[{"matcher":"^Bash$", "hooks":[
        {"type":"command", "command":shlex.join(cmd), "timeout":5}]}]}}
    os.execvp("claude", ["claude", *args, "--setting-sources", "", "--settings", json.dumps(setting)])
