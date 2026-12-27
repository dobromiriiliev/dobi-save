"""Build a reproducible, source-only Python zip application."""

from pathlib import Path
from zipfile import ZIP_STORED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
ENTRY = b"from token_harness.__main__ import main\nraise SystemExit(main())\n"


def build(path, *, launcher=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    entry = ENTRY
    if launcher:
        entry = ENTRY.replace(b"token_harness.__main__", b"token_harness.launcher")
    with path.open("wb") as archive:
        if launcher:
            archive.write(b"#!/usr/bin/env python3\n")
        with ZipFile(archive, "w", compression=ZIP_STORED) as out:
            write_sources(out, entry)
    if launcher:
        path.chmod(0o755)


def write_sources(out, entry):
    out.writestr(ZipInfo("__main__.py"), entry)
    for source in [
        ROOT / "LICENSE",
        ROOT / "token_harness" / "display.js",
        ROOT / "token_harness" / "automatic.js",
        ROOT / "token_harness" / "bridge.cjs",
        *sorted((ROOT / "token_harness").glob("*.py")),
    ]:
        info = ZipInfo(source.relative_to(ROOT).as_posix())
        out.writestr(info, source.read_bytes())


if __name__ == "__main__":
    app = ROOT / "dist" / "dobi-save.pyz"
    build(app)
    app.with_name("token-use-harness.pyz").write_bytes(app.read_bytes())
    build(ROOT / "dist" / "codex-tuh", launcher=True)
