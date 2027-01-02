"""Words that must stand nowhere. They are kept as short hashes so that this file does not spell them."""

import hashlib
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NEVER = {
    "03b3c62c15b2a517",
    "0791d78139005e00",
    "0ccab61f677d1994",
    "139d14b61cae91c7",
    "1604034c5b08259a",
    "17541fb92de3aaf9",
    "1825499a043be3a8",
    "1a6674898edecd10",
    "2288c43a149b2100",
    "2b93b177b55445f5",
    "2dba4ea8ac6fec71",
    "349cffd6623246e1",
    "3a4fcd9449439c5d",
    "3f8b4464a99de3dc",
    "40b0f017997a7a97",
    "4426e54cf6f33618",
    "47da00e0198c8e5c",
    "48297127a961f2a6",
    "67425801bf1a60fe",
    "6e13257c6c22227b",
    "769e3195e125ee20",
    "77173ace11f118f4",
    "7b2c852b2a2d5eea",
    "7d60abb4e9019361",
    "84902820b08764e4",
    "8d5aab607669984a",
    "9c29aa77c9a9a496",
    "a9f41dffb6c61175",
    "aa7982161510c9a0",
    "aaf369274120552b",
    "ab6b6d45e4b3af46",
    "ac87903566d622d4",
    "ae9ea3c22f00baeb",
    "badb8f127e03a5f5",
    "c2db5f365399f860",
    "c2ea72768edcf7f5",
    "c4381d3ce520f607",
    "ccefcd91405c728f",
    "d0fbf2fb747e87e1",
    "d56a6928b3ed98a4",
    "d62af84f47564596",
    "da466390937e011f",
    "e31d426b5d3ff725",
    "e718b2dd3e0ac1f9",
    "f283b06cc668660a",
    "f2e5d75683bf78e6",
    "f39889eb42412593",
    "f845f3deb68c3ad2",
    "f86c08a770fceacf",
    "fa7418ee05920ee3",
    "fe6c940d9a215116",
}
MAKERS = {
    "3ccbd9105a45d8fc",
    "91b6da07adf530f8",
    "9fbf261b62c1d7c0",
    "b016e59ff922942c",
    "bbdefa2950f49882",
    "e993761c2b9c919b",
}


def files(*tops):
    for top in tops:
        for path in [top] if top.is_file() else sorted(top.rglob("*")):
            if path.is_file() and path.suffix not in {".pyc", ".png", ".webp"} and not any(
                    part.startswith(".") or part.endswith(".egg-info") for part in path.relative_to(ROOT).parts[:-1]):
                yield path


def barred(path, hashes):
    text = f"{path.relative_to(ROOT)} {path.read_text()}".lower()
    return [w for w in set(re.findall(r"[a-z]+", text)) if hashlib.sha256(w.encode()).hexdigest()[:16] in hashes]


def test_barred_words_stand_nowhere():
    assert not {str(p): found for p in files(ROOT) if (found := barred(p, NEVER))}


def test_no_maker_of_a_program_is_named_on_the_page_or_in_the_records():
    assert not {str(p): found for p in files(ROOT / "src", ROOT / "data") if (found := barred(p, MAKERS))}
