"""Open a solution export: the .zip from Power Apps, or loose source files."""

from __future__ import annotations

import io
import json
import re
import zipfile

from .facts import UnreadableFile

MAX_FILES = 400
MAX_TEXT = 1_000_000

__all__ = ["UnreadableFile", "open_solution", "solution_version"]


def _wanted(path: str) -> bool:
    low = path.lower()
    return (low.endswith(".pa.yaml") and not low.endswith("_editorstate.pa.yaml")
            or re.search(r"(^|/)workflows/[^/]+\.json$", low) is not None
            or re.search(r"(^|/)roles/[^/]+\.xml$", low) is not None
            or low.endswith("customizations.xml"))


def _tidy(path: str, text: str) -> str:
    text = text.lstrip("\ufeff").replace("\r\n", "\n")
    if path.lower().endswith(".json") and text.count("\n") < 3:
        # Exports put a flow on one line. Line numbers need lines.
        try:
            return json.dumps(json.loads(text), indent=2) + "\n"
        except (json.JSONDecodeError, RecursionError):
            return text
    return text


def _customizations(text: str) -> str:
    """Keep the roles and the table names. The rest of the file can be many megabytes."""
    roles = re.findall(r"<Role\b.*?</Role>", text, re.S)
    names = re.findall(r"<Name\s+LocalizedName=\"[^\"<>]*\"[^<>]*>\w+</Name>", text)
    if not roles:
        return ""
    entities = "\n".join(f"<Entity>{n}</Entity>" for n in dict.fromkeys(names))
    return "<ImportExportXml>\n" + entities + "\n" + "\n".join(roles) + "\n</ImportExportXml>\n"


class _Budget:
    def __init__(self) -> None:
        self.left = 40_000_000

    def read(self, z: zipfile.ZipFile, info: zipfile.ZipInfo) -> bytes:
        with z.open(info) as f:
            data = f.read(self.left + 1)
        self.left -= len(data)
        if self.left < 0:
            raise UnreadableFile("The archive unpacks to more than 40 MB.")
        return data


def _unzip(data: bytes, prefix: str, budget: _Budget, out: dict[str, str], depth: int) -> None:
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for info in z.infolist():
            path = prefix + info.filename.replace("\\", "/")
            if path.lower().endswith(".msapp") and depth == 0:
                before = len(out)
                _unzip(budget.read(z, info), path[: -len(".msapp")] + "/", budget, out, 1)
                if len(out) == before:
                    raise UnreadableFile(
                        f"{path}: this app holds no *.pa.yaml source, so its screens cannot be "
                        "read. Open and save it in a recent version of Power Apps Studio, then "
                        "export again.")
            elif _wanted(path):
                if len(out) >= MAX_FILES:
                    raise UnreadableFile(f"The archive holds more than {MAX_FILES} source files.")
                text = _tidy(path, budget.read(z, info).decode("utf-8", "replace"))
                if path.lower().endswith("customizations.xml"):
                    text = _customizations(text)
                if text:
                    out[path] = text


def solution_version(data: bytes) -> str:
    """The version number in the manifest, or nothing for loose files."""
    if data[:2] != b"PK":
        return ""
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        name = next((n for n in z.namelist() if n.lower() == "solution.xml"), None)
        if not name:
            return ""
        with z.open(name) as f:
            found = re.search(rb"<Version>([\d.]{1,30})</Version>", f.read(1_000_000))
    return found.group(1).decode() if found else ""


def open_solution(name: str, data: bytes) -> dict[str, str]:
    low = name.lower()
    out: dict[str, str] = {}
    if data[:2] == b"PK":
        try:
            _unzip(data, "", _Budget(), out, 0)
        except (zipfile.BadZipFile, NotImplementedError, RuntimeError, EOFError, OSError) as e:
            raise UnreadableFile(f"{name}: the archive is damaged or protected.") from e
        except Exception as e:
            if type(e).__module__ == "zlib":
                raise UnreadableFile(f"{name}: the archive is damaged.") from e
            raise
        if not out:
            raise UnreadableFile(
                f"{name}: no app screens (*.pa.yaml), flows (Workflows/*.json) or security roles "
                "found. Export the solution as unmanaged, with the app saved in a recent version "
                "of Power Apps Studio.")
    elif low.endswith((".pa.yaml", ".json", ".xml")):
        text = _tidy(name, data.decode("utf-8", "replace"))
        out[name] = _customizations(text) if low.endswith("customizations.xml") else text
    else:
        raise UnreadableFile(f"{name}: expected a solution .zip, a .pa.yaml, a flow .json or a "
                             "role .xml.")
    if sum(map(len, out.values())) > MAX_TEXT:
        raise UnreadableFile(f"{name}: more than 1 MB of source text, over this demo's limit.")
    return out
