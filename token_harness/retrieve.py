"""Offline first read of explicitly selected Python sources."""

import ast
import keyword
import re
import stat
import sys
from collections import defaultdict, deque
from dataclasses import dataclass, field
from pathlib import Path


SCOPES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)


@dataclass(eq=False)
class _Statement:
    path: Path
    node: ast.stmt | ast.ExceptHandler | ast.match_case
    owner: "_Statement | None"
    writes: set = field(default_factory=set)
    reads: set = field(default_factory=set)
    calls: set = field(default_factory=set)
    imports: set = field(default_factory=set)

    def match(self, symbol):
        if isinstance(self.node, SCOPES) and self.node.name == symbol:
            return 0, "definition"
        if symbol in self.calls:
            return 1, "call"
        if symbol in self.imports:
            return 4, "import"
        if symbol in self.writes:
            return 2, "binding"
        if symbol in self.reads:
            return 3, "use"
        return None

    def bounds(self):
        node = self.node
        location = node.pattern if isinstance(node, ast.match_case) else node
        start, end = location.lineno, location.end_lineno
        # A compound header must not pull in its entire body. Include decorators.
        if isinstance(node, ast.Match):
            end = max(start, node.cases[0].pattern.lineno - 1)
        elif getattr(node, "body", None):
            first = node.body[0]
            decorators = getattr(first, "decorator_list", [])
            end = max(start, (decorators or [first])[0].lineno - 1)
        if getattr(node, "decorator_list", None):
            start = node.decorator_list[0].lineno
        return start, end


def _statements(path, tree):
    """Group expressions by statement. Each function or class owns its locals."""

    def visit(node, current=None, owner=None):
        if isinstance(node, (ast.stmt, ast.ExceptHandler, ast.match_case)):
            current = _Statement(path, node, owner)
            yield current
            if isinstance(node, SCOPES):
                owner = current
        elif isinstance(node, ast.Name):
            if isinstance(node.ctx, ast.Store):
                current.writes.add(node.id)
            elif isinstance(node.ctx, ast.Load):
                current.reads.add(node.id)
            return  # The sole child is the context already handled above.
        elif isinstance(node, ast.Constant):
            return
        elif isinstance(node, ast.arg):
            current.writes.add(node.arg)
        elif isinstance(node, ast.Attribute):
            current.reads.add(node.attr)
        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                current.calls.add(node.func.id)
            elif isinstance(node.func, ast.Attribute):
                current.calls.add(node.func.attr)
        elif isinstance(node, ast.alias):
            current.imports.add(node.name)
            current.writes.add(node.asname or node.name.split(".")[0])
            return
        for child in ast.iter_child_nodes(node):
            yield from visit(child, current, owner)

    return list(visit(tree))


def _graph(statements):
    """Connect local def-use chains and unambiguous lexical call targets."""
    edges = defaultdict(dict)
    definitions = defaultdict(list)
    for stmt in statements:
        if isinstance(stmt.node, SCOPES):
            definitions[stmt.node.name].append(stmt)
        if stmt.owner and isinstance(stmt.node, ast.Return):
            edges[stmt.owner][stmt] = "return"

    latest = defaultdict(dict)
    for stmt in statements:
        scope = stmt.owner or stmt.path
        if stmt.owner:
            edges[stmt][stmt.owner] = "scope"
        for name in sorted(stmt.reads):
            producer = latest[scope].get(name)
            if producer:
                edges[stmt][producer] = "input"
                edges[producer].setdefault(stmt, "consumer")
        for name in sorted(stmt.calls | stmt.imports):
            targets = definitions[name]
            if len(targets) == 1:
                target = targets[0]
                edges[stmt][target] = "callee" if name in stmt.calls else "imported"
                edges[target][stmt] = "caller" if name in stmt.calls else "import"
        # Function arguments belong to the body, not the enclosing namespace.
        bindings = latest[stmt] if isinstance(stmt.node, SCOPES) else latest[scope]
        for name in stmt.writes:
            bindings[name] = stmt
    return edges


def _rank(statements, symbol):
    hits = []
    for stmt in statements:
        match = stmt.match(symbol)
        if match:
            hits.append((*match, stmt))
    if not hits:
        raise ValueError(f"no identifier match for {symbol}")
    hits.sort(key=lambda item: item[0])
    # Emit all direct matches before paying for a dependency graph. A full
    # byte budget or an all-match file needs no further traversal.
    for _, reason, stmt in hits:
        yield 0, reason, stmt
    if len(hits) == len(statements):
        return
    edges = _graph(statements)
    seen = {stmt for _, _, stmt in hits}
    queue = deque((0, reason, stmt) for _, reason, stmt in hits)
    while queue:
        depth, reason, stmt = queue.popleft()
        if depth:
            yield depth, reason, stmt
        if depth < 3:
            for other, relation in edges[stmt].items():
                if other not in seen:
                    seen.add(other)
                    queue.append((depth + 1, relation, other))


def retrieve(symbol, files, *, limit_bytes=4096):
    """Pack complete, nonoverlapping source ranges into a UTF-8 byte budget."""
    if not symbol.isidentifier() or keyword.iskeyword(symbol):
        raise ValueError("supply one Python identifier")
    if type(limit_bytes) is not int or limit_bytes <= 0:
        raise ValueError("byte limit must be positive")
    sources, statements = {}, []
    for path in dict.fromkeys(map(Path, files)):
        if not stat.S_ISREG(path.lstat().st_mode) or not str(path).isprintable():
            raise ValueError(f"expected a regular Python file: {path!r}")
        text = path.read_bytes().decode("utf-8")
        try:
            tree = ast.parse(text, filename=str(path))
            statements.extend(_statements(path, tree))
        except (SyntaxError, RecursionError) as exc:
            raise ValueError(f"cannot parse {path}: {exc}") from exc
        # Preserve original line endings. str.splitlines also splits inside
        # literals on characters such as U+2028 that Python doesn't count.
        sources[path] = re.findall(r"[^\r\n]*(?:\r\n?|\n|$)", text)

    output, covered = [], defaultdict(set)
    for depth, reason, stmt in _rank(statements, symbol):
        if depth and not output:
            break
        path = stmt.path
        start, end = stmt.bounds()
        span = range(start, end + 1)
        if not covered[path].isdisjoint(span):
            continue
        snippet = "".join(sources[path][start - 1 : end])
        block = f"[{path}:{start}-{end} {reason}]\n{snippet}"
        if not block.endswith(("\n", "\r")):
            block += "\n"
        size = len(block.encode("utf-8"))
        if size <= limit_bytes:
            output.append(block)
            covered[path].update(span)
            limit_bytes -= size
            if not limit_bytes:
                break
    if not output:
        raise ValueError("no complete match fits, increase --limit-bytes")
    return "".join(output)


def _run(args):
    text = retrieve(args.symbol, args.files, limit_bytes=args.limit_bytes)
    sys.stdout.buffer.write(text.encode("utf-8"))
    return 0


def add_commands(subparsers):
    parser = subparsers.add_parser(
        "retrieve", help="find a Python symbol and related source in selected files"
    )
    parser.add_argument("symbol", help="one case-sensitive Python identifier")
    parser.add_argument(
        "files", type=Path, nargs="+", help="explicit UTF-8 Python files"
    )
    parser.add_argument(
        "--limit-bytes",
        type=int,
        default=4096,
        help="maximum UTF-8 output bytes including headers (default 4096)",
    )
    parser.set_defaults(handler=_run)
