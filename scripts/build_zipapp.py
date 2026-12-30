"""Build a reproducible, source-only Python zip application."""

from pathlib import Path
from zipfile import ZIP_STORED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
ENTRY = b"from token_harness.__main__ import main\nraise SystemExit(main())\n"


def build(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as archive:
        with ZipFile(archive, "w", compression=ZIP_STORED) as out:
            write_sources(out, ENTRY)


def write_sources(out, entry):
    out.writestr(ZipInfo("__main__.py"), entry)
    for source in [
        ROOT / "LICENSE",
        *sorted((ROOT / "token_harness").glob("*.py")),
    ]:
        info = ZipInfo(source.relative_to(ROOT).as_posix())
        out.writestr(info, source.read_bytes())


if __name__ == "__main__":
    build(ROOT / "dist" / "dobi-save.pyz")
