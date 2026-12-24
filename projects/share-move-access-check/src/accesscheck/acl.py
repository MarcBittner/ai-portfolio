"""Reads the output of `icacls <folder> /t` and works out what each entry lets a person do with files."""
import re
from dataclasses import dataclass, field, replace

READ, WRITE, MANAGE = 1, 2, 4
RIGHTS = {
    "F": 7, "M": 3, "RX": 1, "R": 1, "W": 2, "GA": 7, "GR": 1, "GW": 2, "GE": 0, "RD": 1, "WD": 2, "AD": 2, "WDAC": 4, "WO": 4, "N": 7,
    "D": 0, "DE": 0, "DC": 0, "RC": 0, "S": 0, "AS": 0, "MA": 7, "REA": 0, "WEA": 0, "X": 0, "RA": 0, "WA": 0,
}
FLAGS = {"I", "OI", "CI", "IO", "NP", "DENY"}
ENTRY = re.compile(r"^(?P<left>.*):(?P<marks>(?:\([^()]+\))+)\s*$")
WELL_KNOWN = ("everyone", "nt authority\\authenticated users", "nt authority\\system", "builtin\\administrators", "builtin\\users", "creator owner",
              "nt authority\\interactive", "nt service\\trustedinstaller")


class InputError(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class Entry:
    who: str
    mask: int
    deny: bool
    inherited: bool
    files: bool     # reaches the files in the folder, not only the folder itself
    text: str


@dataclass(slots=True)
class Folder:
    path: str
    entries: list[Entry] = field(default_factory=list)
    is_file: bool = False

    @property
    def own(self) -> bool:
        return any(not e.inherited for e in self.entries)


SUMMARY = re.compile(r"^Successfully processed \d+ files; Failed processing (\d+) files", re.IGNORECASE)
UNREADABLE = re.compile(r"^\S.*: (Access is denied|The system cannot)", re.IGNORECASE)


def _entry(who: str, marks: str, line: int, made: dict[tuple[str, str], Entry]) -> Entry:
    """A large share repeats a few entries on every folder, so equal entries are one object."""
    if (who, marks) not in made:
        made[who, marks] = _read_entry(who, marks, line)
    return made[who, marks]


def _read_entry(who: str, marks: str, line: int) -> Entry:
    flags, mask = set(), 0
    for group in re.findall(r"\(([^()]+)\)", marks):
        parts = [p.strip().upper() for p in group.split(",")]
        if len(parts) == 1 and parts[0] in FLAGS:
            flags.add(parts[0])
            continue
        for p in parts:
            if p not in RIGHTS:
                raise InputError(f"icacls, line {line}: the right ({p[:20]}) is not one that icacls writes.")
            mask |= RIGHTS[p]
            if p == "N":
                flags.add("DENY")
    return Entry(who, mask, "DENY" in flags, "I" in flags, "OI" in flags, f"{who}:{marks}")


def parse(text: str, known: set[str]) -> list[Folder]:
    """Folders in the order of the output. `known` holds the account names from the other files, in lower case.

    icacls writes the path and the first account on one line with only a space between them, and
    both may hold spaces. The indent of the next line settles it. A single entry has no next line,
    so there the known account names decide.
    """
    lines = text.replace("\ufeff", "").split("\n")
    folders: list[Folder] = []
    listed: set[str] = set()
    made: dict[tuple[str, str], Entry] = {}
    for n, raw in enumerate(lines, 1):
        line = raw.rstrip()
        if not line.strip():
            continue
        m = ENTRY.match(line)
        if not m:
            done = SUMMARY.match(line)
            if UNREADABLE.match(line) or (done and int(done[1])):
                raise InputError(f"icacls, line {n}: icacls could not read everything. Run it as an administrator, or the check has a hole.")
            if done:
                continue
            raise InputError(f"icacls, line {n}: \"{line.strip()[:60]}\" is not an entry like S:\\Folder DOMAIN\\Group:(OI)(CI)(RX).")
        left = m["left"]
        if line[0] in " \t":
            if not folders:
                raise InputError(f"icacls, line {n}: the output starts in the middle of a folder.")
            folders[-1].entries.append(_entry(left.strip(), m["marks"], n, made))
            continue
        cut = _cut(left, lines[n].rstrip() if n < len(lines) else "", known)
        if not cut:
            raise InputError(f"icacls, line {n}: the folder and the account cannot be told apart. Add the account to groups or people.")
        path = left[:cut].rstrip().rstrip("\\") or left[:cut]
        if path.lower() in listed:
            raise InputError(f"icacls, line {n}: {path[:80]} is listed twice.")
        listed.add(path.lower())
        folders.append(Folder(path, [_entry(left[cut:].strip(), m["marks"], n, made)]))
    for f in folders:
        # icacls does not say which paths are files. Only folders hand entries on, so only they carry (OI) or (CI).
        if re.search(r"\.\w{1,8}$", f.path) and not any("(OI)" in e.text.upper() or "(CI)" in e.text.upper() for e in f.entries):
            f.is_file = True
            f.entries = [replace(e, files=True) for e in f.entries]
    if not folders:
        raise InputError("icacls: there is no folder in the text. Paste the output of: icacls S:\\Share /t")
    return folders


def _cut(left: str, following: str, known: set[str]) -> int:
    indent = len(following) - len(following.lstrip(" "))
    if 0 < indent < len(left) and left[indent - 1] == " " and ENTRY.match(following):
        return indent
    for i in range(1, len(left)):
        who = left[i:].lower()
        domain, _, name = who.rpartition("\\")
        # A domain or server name holds no space, a folder name may: S:\Closed Contracts CORP\Domain Users.
        if left[i - 1] == " " and (who in WELL_KNOWN or (name in known and " " not in domain) or re.fullmatch(r"s-1-[\d-]+", who)):
            return i
    return 0
