"""Project-local ranking memory and optional private Drive for desktop exchange.

Only the memory CLI touches the mounted directory. Prompt hooks only consult
bounded local state. No file text, command output or chat history is archived.
"""
import hashlib
from itertools import islice
import json
import os
from pathlib import Path
import re
import stat
import tempfile
import time

SCHEMA = "dobi-save-23.1"
KINDS = ("decision", "preference", "workflow", "constraint", "fact", "lesson",
         "handoff", "issue", "milestone", "test", "result", "glossary", "resource")
ID = re.compile(r"[0-9a-f]{64}")
DAY = 86400
RANK_TTL = 7 * DAY
LIMIT = 256


def encode(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode()


def digest(data):
    return hashlib.sha256(encode(data)).hexdigest()


def directory(path, create=False, private=False):
    if create:
        path.mkdir(mode=0o700, exist_ok=True)
    info = path.lstat()
    if (not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid()
            or (private and info.st_mode & 0o077)):
        raise ValueError("Expected an owned private directory without symlinks")
    return path


def project(create=False):
    root = Path.cwd()
    st = root.stat()
    key = digest([str(root), st.st_dev, st.st_ino])
    base = Path.home()
    for name in (".local", "share", "dobi-save", "memory-v1", key):
        base = directory(base / name, create, name in ("memory-v1", key))
    return base


def read(path):
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as f:
        info = os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or
                info.st_uid != os.getuid() or info.st_size > 8192):
            raise ValueError("Unsafe memory file")
        data = f.read(8193)
        if len(data) > 8192:
            raise ValueError("Oversized memory file")
        value = json.loads(data)
        if not isinstance(value, dict):
            raise ValueError("Expected an object")
        return value


def write(path, value):
    data = encode(value)
    if len(data) > 8192:
        raise ValueError("Memory record too large")
    fd, tmp = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        os.replace(tmp, path)
    finally:
        Path(tmp).unlink(missing_ok=True)


def files(folder):
    # Ignore Drive conflict copies, temporary names and non-record files.
    names = os.listdir(folder)
    if len(names) > 1024:
        raise ValueError("Too many memory files in one directory")
    # Every accepted name is lowercase ASCII under the same parent.
    return [folder / name for name in sorted(names)
            if name.endswith(".json") and ID.fullmatch(name[:-5])]


def rank_valid(record, key, now):
    return (set(record) == {"key", "at", "ids"} and record["key"] == key
            and type(record["at"]) is int and 0 <= now - record["at"] < RANK_TTL
            and type(record["ids"]) is list and 1 <= len(record["ids"]) <= 8
            and all(type(i) is int and 1 <= i <= 8192 for i in record["ids"]))


def cache_put(folder, record):
    path = folder / (record["key"] + ".json")
    items = files(folder)
    if not path.exists() and len(items) >= LIMIT:
        # Only the private local cache is pruned. Never delete Drive objects.
        oldest = min(items, key=lambda f: f.lstat().st_mtime_ns)
        oldest.unlink(missing_ok=True)
    write(path, record)


def ranked(name, value, query, model, blocks, compute):
    """All inputs are fingerprinted again before a cached ID can be reused."""
    if os.name != "posix" or os.environ.get("DOBI_SAVE_MEMORY") == "0":
        return compute()
    key = digest([SCHEMA, name, value, query, model, list(blocks.items())])
    now = int(time.time())
    try:
        folder = directory(project() / "ranks", private=True)
        row = read(folder / (key + ".json"))
        if rank_valid(row, key, now) and all(i in blocks for i in row["ids"]):
            return row["ids"]
    except (OSError, ValueError, RecursionError):
        pass
    ids = compute()
    try:
        record = {"key": key, "at": now, "ids": ids}
        if rank_valid(record, key, now) and all(i in blocks for i in ids):
            cache_put(directory(project(True) / "ranks", True, True), record)
    except (OSError, ValueError, RecursionError):
        pass
    return ids


def drive(account, space, create=False):
    if (not isinstance(account, str) or not re.fullmatch(r"[A-Za-z0-9._+-]{1,80}@[A-Za-z0-9.-]{1,80}", account)
            or not isinstance(space, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,62}", space)):
        raise ValueError("Specify a Drive for desktop account and a lowercase project slug")
    # Never create a fake provider mount, search for a fallback account, or
    # follow a Drive shortcut. The local config is outside the repository.
    path = Path.home()
    for name in ("Library", "CloudStorage", "GoogleDrive-" + account, "My Drive"):
        path = directory(path / name)
    for name in ("Dobi Save", "Memory v1", space):
        path = directory(path / name, create)
    return path


def note_valid(obj, key, now):
    if set(obj) != {"kind", "text", "at", "until"} or digest(obj) != key:
        return False
    text = obj["text"]
    return (obj["kind"] in KINDS and type(obj["at"]) is int and type(obj["until"]) is int
            and obj["at"] <= now < obj["until"] <= obj["at"] + DAY * 365
            and isinstance(text, str) and 3 <= len(text) <= 500 and text.isprintable()
            and not re.search(r"(?i)(?:[<>\x60]|\[tuh:|-----BEGIN|\b(?:password|api[_ -]?key|authorization|"
                              r"cookie|bearer|secret|session[_-]?id|private key|credentials?)\b|"
                              r"/Users/|[\w.+-]+@[\w.-]+\.[a-z]+|(?:sk-|gh[pousr]_|AKIA)[\w-]{8,}|"
                              r"[A-Za-z0-9_+/=-]{36,}|\d{12,})", text))


def records(folder, valid):
    now = int(time.time())
    for path in files(folder):
        try:
            obj = read(path)
            key = path.stem
            if valid(obj, key, now):
                yield key, obj
        except (OSError, ValueError, TypeError, RecursionError):
            continue


_IGNORED = frozenset({
    "the", "for", "project", "what", "how", "does", "memory", "are",
    "this", "our", "from", "when", "which", "that", "with", "and",
    "team", "about", "say", "says", "where", "who", "why"})


def notes(query, auto=False):
    if auto and os.environ.get("DOBI_SAVE_MEMORY") == "0":
        return []
    try:
        tokens = re.findall(r"[a-z0-9_]{3,}", query.lower())
        wanted = set(tokens) - _IGNORED
        minimum = 2 if auto else 1
        # A distinct-word intersection can never exceed the query's size.
        if query and len(wanted) < minimum:
            return []
        phrases = {(a, b) for a, b in zip(tokens, tokens[1:]) if a in wanted and b in wanted}
        folder = directory(project() / "notes", private=True)
        hits = []
        for key, obj in records(folder, note_valid):
            score = pair_score = 0
            if query:
                words = re.findall(r"[a-z0-9_]{3,}", (obj["text"] + " " + obj["kind"]).lower())
                score = len(wanted.intersection(words))
                if score < minimum:
                    continue
                # Query pairs already exclude ignored words. Preserve adjacency
                # in the note, counting repeated matching pairs only once.
                if phrases:
                    pair_score = len(phrases.intersection(zip(words, words[1:])))
            hits.append((score, pair_score, obj["at"], key, obj))
        top = sorted(hits, reverse=True)[:2 if auto else LIMIT]
        return [(key, obj) for _, _, _, key, obj in top]
    except (OSError, ValueError, RecursionError):
        return []


def connect(config, account, space):
    # Explicit connect never silently crosses projects. A binding persists
    # even when the app goes offline. No automatic background network calls.
    link = {"account": account, "space": space}
    if config.exists() and read(config) != link:
        raise ValueError("Use another project directory for a different Drive binding")
    prior = config.with_name("binding.json")
    if prior.exists() and read(prior) != link:
        raise ValueError("Project already bound to another space. Use a separate working directory")
    path = drive(account, space, True)
    for name in ("notes", "ranks"):
        directory(path / name, True)
    write(prior, link)
    write(config, link)
    return path


def exchange(root, remote, include_ranks):
    local_notes = directory(root / "notes", True, True)
    shared = directory(remote / "notes")
    received = directory(root / "review", True, True)
    pending = directory(root / "outbox", True, True)
    approved = dict(records(local_notes, note_valid))
    sent = staged = ranks_in = ranks_out = 0
    for key, obj in records(pending, note_valid):
        if approved.get(key) != obj:
            continue
        target = shared / (key + ".json")
        if not target.exists():
            write(target, obj)
        if read(target) != obj:
            raise ValueError("Drive note conflict")
        (pending / target.name).unlink(missing_ok=True)
        sent += 1
    incoming_notes = dict(records(shared, note_valid))
    for path in files(received):
        if path.stem not in incoming_notes or path.stem in approved:
            path.unlink(missing_ok=True)
    for key, obj in incoming_notes.items():
        if key not in approved:
            write(received / (key + ".json"), obj)
            staged += 1
    if include_ranks:
        local = directory(root / "ranks", True, True)
        remote_ranks = directory(remote / "ranks")
        saved = dict(records(local, rank_valid))
        incoming = dict(records(remote_ranks, rank_valid))
        for key, obj in islice(incoming.items(), LIMIT):
            if key not in saved:
                cache_put(local, obj)
                ranks_in += 1
        room = max(0, 960 - len(files(remote_ranks)))
        for key, obj in saved.items():
            target = remote_ranks / (key + ".json")
            if key not in incoming and (room or target.exists()):
                if not target.exists():
                    room -= 1
                write(target, obj)
                if read(target) != obj:
                    raise ValueError("Drive ranking conflict")
                ranks_out += 1
    return dict(sent=sent, pending_review=staged, ranks_imported=ranks_in, ranks_exported=ranks_out)


def manage(args):
    if os.name != "posix":
        raise ValueError("Project memory requires POSIX file protections")
    action = args.action
    root = project(True)
    config = root / "drive.json"
    folder = directory(root / "notes", True, True)
    review = directory(root / "review", True, True)
    pending = directory(root / "outbox", True, True)
    if action == "connect":
        print(connect(config, args.account, args.project))
    elif action == "disconnect":
        config.unlink(missing_ok=True)
        print("Disconnected. Local and Drive records retained.")
    elif action == "status":
        state = {"connected": False, "notes": len(notes("")),
                 "outbox": len(list(records(pending, note_valid)))}
        if config.exists():
            try:
                state.update(path=str(drive(**read(config))), connected=True)
            except (OSError, ValueError):
                state["offline"] = True
        print(json.dumps(state))
    elif action == "add":
        now = int(time.time())
        note = dict(text=args.text.strip(), kind=args.kind, at=now, until=now + args.days * DAY)
        key = digest(note)
        if not note_valid(note, key, now):
            raise ValueError("Use a short, non-sensitive single line and a lifetime of 1–365 days")
        if args.share:
            if not config.exists():
                raise ValueError("Connect this project before marking notes for sync")
        write(folder / (key + ".json"), note)
        if args.share:
            write(pending / (key + ".json"), note)
        print(key)
    elif action == "sync":
        print(json.dumps(exchange(root, drive(**read(config)), args.rankings)))
    elif action in ("review", "find"):
        result = list(records(review, note_valid)) if action == "review" else notes(args.query)
        print(json.dumps(dict(result), indent=2))
    elif action in ("approve", "forget"):
        if not ID.fullmatch(args.id):
            raise ValueError("Use the full reviewed record ID")
        name = args.id + ".json"
        if action == "approve":
            obj = read(review / name)
            if not note_valid(obj, args.id, int(time.time())):
                raise ValueError("Modified or expired record")
            write(folder / name, obj)
        else:
            (folder / name).unlink(missing_ok=True)
            (pending / name).unlink(missing_ok=True)
        (review / name).unlink(missing_ok=True)
    elif action == "clear-cache":
        for path in files(directory(root / "ranks", True, True)):
            path.unlink(missing_ok=True)
    return 0


def add_commands(commands):
    group = commands.add_parser("memory", help="manage project memory and optional Drive for desktop sync")
    group.set_defaults(handler=manage)
    actions = group.add_subparsers(dest="action", required=True)
    bind = actions.add_parser("connect", help="bind this directory to a private Drive project")
    bind.add_argument("--account", required=True)
    bind.add_argument("--project", required=True)
    add = actions.add_parser("add", help="save one approved project note locally")
    add.add_argument("kind", choices=KINDS)
    add.add_argument("text")
    add.add_argument("--days", type=int, default=90)
    add.add_argument("--share", action="store_true", help="queue this note for the next memory sync")
    actions.add_parser("sync").add_argument("--rankings", action="store_true",
        help="also exchange opaque ranking fingerprints and numeric block IDs")
    actions.add_parser("find").add_argument("query", nargs="?", default="")
    for name in ("status", "disconnect", "clear-cache", "review"):
        actions.add_parser(name)
    for name in ("approve", "forget"):
        actions.add_parser(name).add_argument("id")
