"""Read what a visitor sent. Runs as `python -I upload.py` in a process of its own with hard limits.

The files stay in memory: nothing is written to disk, imported or run. This process may be
stopped at any moment, and the page only learns that it was.
"""

import base64
import binascii
import io
import json
import resource
import stat
import sys
import zipfile
import zlib
from pathlib import Path

MEMORY = 128 * 2**20
CPU_SECONDS = 10
MAX_ENTRIES = 5000
MAX_FILE = 400_000
MAX_TOTAL = 4_000_000
SKIP = {".venv", "venv", "node_modules", "site-packages", "__MACOSX"}


class Unusable(Exception):
    pass


def safe_name(name: str) -> bool:
    parts = name.replace("\\", "/").split("/")
    return not (name.startswith(("/", "\\")) or ".." in parts or ":" in parts[0] or "\0" in name or len(name) > 300)


def unzip(data: bytes) -> tuple[dict[str, str], list[dict]]:
    """The Python files of an archive, and what was left out and why."""
    files: dict[str, str] = {}
    refused: list[dict] = []
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except (zipfile.BadZipFile, ValueError, NotImplementedError, OSError, IndexError, UnicodeDecodeError):
        raise Unusable("This is not a zip file that can be read.") from None
    entries = archive.infolist()
    if len(entries) > MAX_ENTRIES:
        raise Unusable(f"The zip holds {len(entries)} files. The limit is {MAX_ENTRIES}.")
    total = 0
    for entry in entries:
        name = entry.filename

        def refuse(why: str, name=name) -> None:
            refused.append({"file": name[:120], "why": why})
        if entry.is_dir() or not name.endswith(".py") or SKIP & set(name.split("/")):
            continue
        if not safe_name(name):
            refuse("the path leaves the folder")
        elif stat.S_ISLNK(entry.external_attr >> 16):
            refuse("a link, not a file")
        elif entry.flag_bits & 1:
            refuse("protected with a password")
        elif name in files:
            refuse("a second file with the same name")
        else:
            try:
                # The size in the header can lie, so the limit is on what really comes out.
                with archive.open(entry) as source:
                    content = source.read(MAX_FILE + 1)
            except (zipfile.BadZipFile, zlib.error, NotImplementedError, OSError, EOFError, RuntimeError, ValueError):
                refuse("damaged")
                continue
            if len(content) > MAX_FILE:
                refuse(f"larger than {MAX_FILE // 1000} KB")
                continue
            total += len(content)
            if total > MAX_TOTAL:
                raise Unusable(f"The Python files add up to more than {MAX_TOTAL // 10**6} MB.")
            files[name] = content.decode("utf-8", errors="replace")
    return files, refused


def read(request: dict) -> dict:
    files, refused = {}, []
    if request.get("zip"):
        try:
            files, refused = unzip(base64.b64decode(request["zip"], validate=True))
        except binascii.Error:
            raise Unusable("The upload arrived damaged.") from None
    for item in request.get("files", []):
        name = item["name"] if item["name"].endswith(".py") else item["name"] + ".py"
        if not safe_name(name):
            refused.append({"file": name[:120], "why": "the path leaves the folder"})
        elif len(item["text"]) > MAX_FILE:
            refused.append({"file": name[:120], "why": f"larger than {MAX_FILE // 1000} KB"})
        else:
            files[name] = item["text"]
    if not files:
        reasons = "; ".join(f"{r['file']}: {r['why']}" for r in refused[:5])
        raise Unusable("No Python files to read." + (f" Left out: {reasons}." if reasons else ""))
    from sharedfate.check import check

    answer = check(files, request.get("traffic", ""), request["processes"], request["pool"], request["db_limit"])
    scan = answer["scan"]
    if not scan["routes"]:
        broken = "; ".join(f"{u['file']}:{u['line']} could not be read ({u['why']})" for u in scan["unreadable"][:5])
        raise Unusable("No FastAPI routes were found in these files." + (f" {broken}." if broken else ""))
    return {**answer, "refused": refused}


def main() -> None:
    resource.setrlimit(resource.RLIMIT_AS, (MEMORY, MEMORY))
    resource.setrlimit(resource.RLIMIT_CPU, (CPU_SECONDS, CPU_SECONDS))
    resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    try:
        answer = read(json.loads(sys.stdin.buffer.read()))
    except Unusable as error:
        answer = {"error": str(error)}
    except (MemoryError, RecursionError):
        answer = {"error": "Reading these files needs more memory than this page allows."}
    sys.stdout.write(json.dumps(answer))


if __name__ == "__main__":
    main()
