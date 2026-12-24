"""Reads a COBOL copybook and lays it over the bytes of a record."""
import re
from dataclasses import dataclass, field
from decimal import Decimal

MAX_FIELDS = 400
USAGES = {"COMP-3": "packed", "COMPUTATIONAL-3": "packed", "PACKED-DECIMAL": "packed", "COMP": "binary", "COMP-4": "binary",
          "COMP-5": "binary", "COMPUTATIONAL": "binary", "BINARY": "binary", "DISPLAY": "display"}


class CopybookError(ValueError):
    pass


@dataclass
class Item:
    level: int
    name: str
    line: int
    picture: str = ""
    usage: str = "display"
    occurs: int = 1
    redefines: str = ""
    children: list["Item"] = field(default_factory=list)

    @property
    def numeric(self) -> bool:
        return bool(self.picture) and not re.search(r"[XA]", self.picture)

    @property
    def digits(self) -> int:
        return self.picture.count("9")

    @property
    def scale(self) -> int:
        return self.picture.split("V")[1].count("9") if "V" in self.picture else 0

    @property
    def unit(self) -> int:
        """Bytes of one occurrence."""
        if not self.picture:
            return sum(c.unit * c.occurs for c in self.children if not c.redefines)
        if self.usage == "packed":
            return self.digits // 2 + 1
        if self.usage == "binary":
            return 2 if self.digits <= 4 else 4 if self.digits <= 9 else 8
        return len(self.picture.replace("S", "").replace("V", ""))

    def describe(self) -> str:
        short = re.sub(r"(.)\1{2,}", lambda m: f"{m[1]}({len(m[0])})", self.picture)
        return f"PIC {short}" + {"packed": " COMP-3", "binary": " COMP"}.get(self.usage, "")


@dataclass
class Cell:
    name: str
    offset: int
    length: int
    describe: str
    hex: str
    value: str
    fault: str
    kind: str


def _sentences(text: str):
    """Statements with the line they start on. Columns 1 to 6 are dropped only where the source is in fixed format."""
    joined, start = "", 0
    for no, raw in enumerate(text.replace("\r", "").replace("\t", "    ").split("\n"), 1):
        line = raw[6:72] if re.match(r"^(\d{6}| {6})", raw) else raw
        line = line.split("*>")[0]
        if line.lstrip().startswith("*") or not line.strip():
            continue
        if line.startswith("/"):
            continue
        start = start or no
        joined += " " + line
        while m := re.search(r"\.(\s|$)", joined):
            yield start, joined[:m.start()].strip()
            joined = joined[m.end():]
            start = no if joined.strip() else 0
    if joined.strip():
        raise CopybookError(f"Line {start}: the last entry has no period.")


def _expand(picture: str, line: int) -> str:
    def repeat(m):
        if int(m[2]) > 32000:
            raise CopybookError(f"Line {line}: PIC {picture[:20]} is longer than this reader accepts.")
        return m[1] * int(m[2])
    full = re.sub(r"(.)\((\d{1,6})\)", repeat, picture.upper())
    if not re.fullmatch(r"S?9*V?9*|[XA9]+", full) or not re.search(r"[9XA]", full):
        raise CopybookError(f"Line {line}: PIC {picture[:20]} is not supported. Use X, A, 9, S and V.")
    return full


def parse(text: str) -> list[Item]:
    """The 01 records of a copybook. A copybook that starts at a lower level is wrapped in one record."""
    top = Item(0, "", 0)
    stack = [top]
    count = 0
    for line, entry in _sentences(text):
        words = entry.split()
        if not words:
            continue
        if not re.fullmatch(r"[0-9]{1,2}", words[0]):
            raise CopybookError(f"Line {line}: \"{entry[:30]}\" does not start with a level number.")
        level = int(words[0])
        if level == 88:
            continue
        if level in (66, 77, 78) or not 1 <= level <= 49:
            raise CopybookError(f"Line {line}: level {words[0]} is not supported.")
        count += 1
        if count > MAX_FIELDS:
            raise CopybookError(f"The copybook has more than {MAX_FIELDS} fields.")
        name = words[1].upper() if len(words) > 1 and words[1].upper() not in ("PIC", "PICTURE") else "FILLER"
        rest = " " + entry.upper() + " "
        item = Item(level, name, line)
        if m := re.search(r"\sPIC(?:TURE)?\s+(?:IS\s+)?(\S+)", rest):
            item.picture = _expand(m[1], line)
        if m := re.search(r"\sREDEFINES\s+(\S+)", rest):
            item.redefines = m[1]
        if m := re.search(r"\sOCCURS\s+(\d+)(?:\s+TO\s+(\d+))?", rest):
            if m[2]:
                raise CopybookError(f"Line {line}: OCCURS with a varying count is not supported.")
            item.occurs = int(m[1])
            if not 1 <= item.occurs <= 1000:
                raise CopybookError(f"Line {line}: OCCURS must be from 1 to 1000.")
        if m := re.search(r"\s(COMP-[12]|COMPUTATIONAL-[12]|INDEX|POINTER|NATIONAL)\s", rest):
            raise CopybookError(f"Line {line}: {m[1]} is not supported.")
        named = [usage for word, usage in USAGES.items() if re.search(rf"\s{word}\s", rest)]
        if re.search(r"\s(SIGN|SYNC|SYNCHRONIZED)\s", rest):
            raise CopybookError(f"Line {line}: SIGN and SYNC clauses are not supported.")
        if item.numeric and item.usage != "display" and item.digits > 18:
            raise CopybookError(f"Line {line}: more than 18 digits.")
        while stack[-1].level >= level:
            stack.pop()
        if stack[-1].picture:
            raise CopybookError(f"Line {line}: {name} stands under {stack[-1].name}, which has a PIC of its own.")
        if item.redefines and level > 1 and item.redefines not in [c.name for c in stack[-1].children]:
            raise CopybookError(f"Line {line}: {name} REDEFINES {item.redefines}, which is not a field before it in the same group.")
        item.usage = named[-1] if named else stack[-1].usage
        stack[-1].children.append(item)
        stack.append(item)
    if not top.children:
        raise CopybookError("No field was found. Paste the lines that start with a level number.")
    for item in _walk(top):
        if item is not top and not item.picture and not item.children:
            raise CopybookError(f"Line {item.line}: {item.name} has no PIC and no fields under it.")
    if any(c.level != 1 for c in top.children):
        return [Item(1, "RECORD", 0, children=top.children)]
    return top.children


def _walk(item: Item):
    yield item
    for child in item.children:
        yield from _walk(child)


def cells(record: Item, data: bytes, ebcdic: bool = False) -> list[Cell]:
    out: list[Cell] = []

    def lay(items: list[Item], base: int, suffix: str):
        at, where = base, {}
        for item in items:
            start = where.get(item.redefines, at) if item.redefines else at
            where[item.name] = start
            for n in range(item.occurs):
                here = start + n * item.unit
                mark = f"{suffix}({n + 1})" if item.occurs > 1 else suffix
                if item.picture:
                    if len(out) >= 2000:
                        raise CopybookError("The record has more than 2000 fields once OCCURS is spread out.")
                    out.append(_cell(item, item.name + mark, here, data, ebcdic))
                else:
                    lay(item.children, here, mark)
            if not item.redefines:
                at = start + item.occurs * item.unit

    lay(record.children if record.children else [record], 0, "")
    return out


def _cell(item: Item, name: str, at: int, data: bytes, ebcdic: bool) -> Cell:
    raw = data[at:at + item.unit]
    value, fault = "", ""
    if len(raw) < item.unit:
        short = item.unit - len(raw)
        fault = f"The record ends {short} byte{'' if short == 1 else 's'} too early for this field."
    elif not item.numeric:
        value = raw.decode("cp037" if ebcdic else "latin-1")
        value = "".join(c if c.isprintable() else "." for c in value)
    elif item.usage == "packed":
        value, fault = unpack(raw, item.scale, ebcdic)
    elif item.usage == "binary":
        value = str(Decimal(int.from_bytes(raw, "big", signed="S" in item.picture)).scaleb(-item.scale))
    else:
        value, fault = _zoned(raw, item, ebcdic)
    kind = "group" if name.startswith("FILLER") else item.usage if item.numeric else "text"
    return Cell(name, at, item.unit, item.describe(), raw.hex().upper(), value, fault, kind)


def unpack(raw: bytes, scale: int, ebcdic: bool = False) -> tuple[str, str]:
    """The value of a packed field, or what is wrong with its bytes."""
    nibbles = raw.hex()
    if nibbles[:-1].isdigit() and nibbles[-1] in "abcdef":
        number = Decimal(int(nibbles[:-1])).scaleb(-scale)
        value = str(-number if nibbles[-1] in "bd" else number)
        if nibbles[-1] in "cdf":
            return value, ""
        return "", f"The sign half byte is {nibbles[-1].upper()}. The NUMERIC test takes only C, D and F. Arithmetic on z/OS would still read it as {value}."
    return "", _why_not_packed(raw, ebcdic)


def _why_not_packed(raw: bytes, ebcdic: bool) -> str:
    if raw == b"\x20" * len(raw):
        return ("Every byte is X'20', an ASCII space." + (" The file was not translated to EBCDIC." if ebcdic else " The sender left the amount blank."))
    if raw == b"\x40" * len(raw):
        return "Every byte is X'40', an EBCDIC space." + (" The sender left the amount blank." if ebcdic else " The file was not translated.")
    if raw == b"\x00" * len(raw):
        return "Every byte is X'00', low values. The field was never given a number, and the last half byte must be a sign."
    if all(0x30 <= b <= 0x39 for b in raw) or all(0xF0 <= b <= 0xF9 for b in raw):
        return "These are readable digits, one to a byte. The sender wrote the amount as display, not as COMP-3."
    nibbles = raw.hex()
    if nibbles[-1].isdigit():
        return f"The last half byte is {nibbles[-1].upper()}, not a sign such as C or D. The fields may have moved by some bytes."
    bad = next(n for n in nibbles[:-1] if not n.isdigit())
    return f"Half byte {bad.upper()} stands where a digit from 0 to 9 must be."


def _zoned(raw: bytes, item: Item, ebcdic: bool) -> tuple[str, str]:
    zone = 0xF0 if ebcdic else 0x30
    digits, negative = [], False
    for i, b in enumerate(raw):
        last = i == len(raw) - 1 and "S" in item.picture
        if zone <= b <= zone + 9:
            digits.append(b - zone)
        elif last and ebcdic and (b >> 4) in (0xC, 0xD) and b & 15 <= 9:
            digits.append(b & 15)
            negative = b >> 4 == 0xD
        elif last and not ebcdic and 0x70 <= b <= 0x79:
            digits.append(b - 0x70)
            negative = True
        else:
            return "", f"Byte {i + 1} is X'{b:02X}', not a digit."
    number = Decimal(int("".join(map(str, digits)))).scaleb(-item.scale)
    text = str(-number if negative else number)
    return (text if item.scale else "".join(map(str, digits)) if not negative else text), ""


def pack(cents: int, size: int) -> bytes:
    digits = str(abs(cents)).rjust(size * 2 - 1, "0")
    if len(digits) > size * 2 - 1:
        raise ValueError("too large")
    return bytes.fromhex(digits + ("d" if cents < 0 else "c"))
