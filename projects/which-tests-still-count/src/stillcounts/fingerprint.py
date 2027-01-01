"""What the compiler made of each function, read from the object files."""

import hashlib
from dataclasses import dataclass
from pathlib import Path

from elftools.elf.elffile import ELFFile
from elftools.elf.relocation import RelocationSection

SHF_WRITE_ALLOC_EXEC = 0x2, 0x4


class Unreadable(Exception):
    """Something in a compiled file is missing, broken or of a kind this tool does not know."""


@dataclass(frozen=True)
class Program:
    functions: dict  # "file.c:name" -> hash
    program: str  # every loaded byte of every object


def _digest(*parts):
    return hashlib.sha256(repr(parts).encode()).hexdigest()


class _Object:
    def __init__(self, path):
        self.name = path.stem + ".c"
        elf = ELFFile(path.open("rb"))
        if elf["e_type"] != "ET_REL":
            raise Unreadable(f"{path.name} is not an object file")
        self.sections = []
        for section in elf.iter_sections():
            data = b""
            if section["sh_type"] not in ("SHT_NOBITS", "SHT_NULL"):
                data = section.data()
                if len(data) != section["sh_size"]:
                    raise Unreadable(f"{path.name} is cut short")
            self.sections.append((section.name, section["sh_type"], section["sh_flags"], section["sh_size"], data))
        symtab = elf.get_section_by_name(".symtab")
        if symtab is None:
            raise Unreadable(f"{path.name} has no symbol table")
        self.symbols = [
            (s.name, s["st_info"]["type"], s["st_info"]["bind"], s["st_shndx"], s["st_value"])
            for s in symtab.iter_symbols()
        ]
        self.relocations = {}
        for section in elf.iter_sections():
            if isinstance(section, RelocationSection):
                if not section.is_RELA():
                    raise Unreadable(f"{path.name} has relocations of an unknown kind")
                self.relocations[section["sh_info"]] = sorted(
                    (r["r_offset"], r["r_info_type"], r["r_info_sym"], r["r_addend"])
                    for r in section.iter_relocations()
                )
        self.functions = {}  # section index -> function name
        for name, kind, _, index, _ in self.symbols:
            if kind == "STT_FUNC" and isinstance(index, int):
                if "." in name or self.sections[index][0] != f".text.{name}":
                    raise Unreadable(f"{path.name}: {name} is not a function this tool knows how to read")
                self.functions[index] = name
        for index, (name, _, flags, size, _) in enumerate(self.sections):
            if flags & 0x4 and size and index not in self.functions:
                raise Unreadable(f"{path.name}: code in {name} belongs to no function")


def _section_hash(obj, index, globals_, seen):
    """A section's bytes and what they point at. Another function counts by its name only."""
    name, _, _, size, data = obj.sections[index]
    if (obj.name, index) in seen:
        return ("again", name)
    seen = seen | {(obj.name, index)}
    relocations = []
    for offset, kind, symbol, addend in obj.relocations.get(index, []):
        relocations.append((offset, kind, _target(obj, symbol, globals_, seen), addend))
    return _digest(size, data, relocations)


def _target(obj, number, globals_, seen):
    name, kind, _, index, value = obj.symbols[number]
    if index == "SHN_UNDEF":
        if name not in globals_:
            return ("outside", name)
        other, index, value = globals_[name]
        return ("function", name) if index in other.functions else ("data", name, value,
                                                                      _section_hash(other, index, globals_, seen))
    if index == "SHN_ABS":
        return ("number", name, value)
    if not isinstance(index, int):
        raise Unreadable(f"{obj.name}: symbol {name} is of an unknown kind")
    if index in obj.functions:
        return ("function", obj.functions[index], value)
    label = "" if kind == "STT_SECTION" or name.startswith((".", "$")) else name
    return ("data", label, value, _section_hash(obj, index, globals_, seen))


def load(build_dir):
    """Fingerprints of one build. `parts.txt` names the object files that have to be there."""
    build_dir = Path(build_dir)
    try:
        parts = (build_dir / "parts.txt").read_text().split()
        objects = [_Object(build_dir / "obj" / f"{part}.o") for part in parts]
        globals_ = {}
        for obj in objects:
            for name, _, bind, index, value in obj.symbols:
                if bind == "STB_GLOBAL" and isinstance(index, int):
                    globals_[name] = (obj, index, value)
        functions, everything = {}, []
        for obj in objects:
            for index, name in obj.functions.items():
                functions[f"{obj.name}:{name}"] = _section_hash(obj, index, globals_, frozenset())
            for index, (name, _, flags, size, _) in enumerate(obj.sections):
                if flags & 0x2 and size and not name.startswith(".note"):
                    everything.append((obj.name, name, _section_hash(obj, index, globals_, frozenset())))
        return Program(functions, _digest(sorted(everything)))
    except Unreadable:
        raise
    except Exception as error:  # a broken file can fail anywhere inside the ELF reader
        raise Unreadable(str(error)) from error


def test_object(path):
    """A compiled test as one hash: all it loads, and the names it calls."""
    try:
        obj = _Object(Path(path))
        return _digest(sorted(
            (name, _section_hash(obj, index, {}, frozenset()))
            for index, (name, _, flags, size, _) in enumerate(obj.sections)
            if flags & 0x2 and size and not name.startswith(".note")
        ))
    except Unreadable:
        raise
    except Exception as error:
        raise Unreadable(str(error)) from error
