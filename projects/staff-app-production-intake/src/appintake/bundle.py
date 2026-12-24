"""Turns what a visitor hands in (pasted text, a .py file or a .zip) into {path: source}. Nothing is written to disk."""
import io
import re
import zipfile

MAX_FILES = 40
MAX_BYTES = 200_000
SKIP = re.compile(r"(^|/)(\.git|\.venv|venv|node_modules|__pycache__|__MACOSX|dist|build)/|(^|/)\.DS_Store$")
TEXT = re.compile(r"\.(py|js|jsx|mjs|ts|tsx|vue|sh|ps1|bat|vbs|rb|php|java|go|cs|ipynb|html|sql|bas|rs|txt|toml|json|jsonl|ya?ml|cfg|ini|env|md"
                  r"|lock|csv)$|(^|/)(Dockerfile|Pipfile\.lock|\.env[\w.]*)$", re.IGNORECASE)
HEADER = re.compile(r"^=== +(\S.*?)\s*$")


class BadBundle(ValueError):
    pass


def clean_path(path: str) -> str:
    path = path.replace("\\", "/").strip().lstrip("/")
    if not path or len(path) > 200 or ".." in path.split("/") or not path.isprintable():
        raise BadBundle(f"This file name cannot be used: {path[:60]!r}")
    return path


def check(files: dict[str, str]) -> dict[str, str]:
    if len(files) > MAX_FILES:
        raise BadBundle(f"{len(files)} files is too many. The limit is {MAX_FILES}")
    if sum(len(t.encode("utf-8", "replace")) for t in files.values()) > MAX_BYTES:
        raise BadBundle(f"The source is larger than {MAX_BYTES // 1000} KB")
    return {clean_path(p): t.replace("\x00", "") for p, t in files.items()}


def from_text(text: str, name: str = "app.py") -> dict[str, str]:
    """`=== path` on a line of its own starts a new file. Text without any such line is one Python file."""
    files: dict[str, list[str]] = {}
    current = None
    for line in text.splitlines():
        if header := HEADER.match(line):
            current = files.setdefault(header[1], [])
        elif current is not None:
            current.append(line)
        elif line.strip():
            current = files.setdefault(name, [line])
    if not files:
        raise BadBundle("There is no code in this text")
    return check({p: "\n".join(lines) + "\n" for p, lines in files.items()})


def from_upload(name: str, content: bytes) -> dict[str, str]:
    if not name.lower().endswith(".zip"):
        try:
            return from_text(content.decode("utf-8-sig"), clean_path(name or "app.py"))
        except UnicodeDecodeError:
            raise BadBundle("This file is not text. Send a .py or a .zip file") from None
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            entries = [e for e in archive.infolist() if not e.is_dir() and not SKIP.search(e.filename) and TEXT.search(e.filename)]
            if not entries:
                raise BadBundle("There is no source code in this .zip")
            if len(entries) > MAX_FILES:
                raise BadBundle(f"{len(entries)} files is too many. The limit is {MAX_FILES}")
            files, room = {}, MAX_BYTES
            for e in entries:
                # The size in the archive's own index can lie, so read one byte past the room that is left.
                with archive.open(e) as f:
                    data = f.read(room + 1)
                room -= len(data)
                if room < 0:
                    raise BadBundle(f"The source is larger than {MAX_BYTES // 1000} KB")
                files[e.filename] = data.decode("utf-8", "replace")
    except (zipfile.BadZipFile, NotImplementedError, RuntimeError, OSError, EOFError, ValueError) as e:
        if isinstance(e, BadBundle):
            raise
        raise BadBundle("This .zip file cannot be opened") from None
    return check(files)
