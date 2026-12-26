"""Splits source code into tokens with their line numbers. Comments are kept apart."""
import re
from dataclasses import dataclass
from sys import intern

SHARED = "if else for while do switch case default break continue return new class try catch finally throw this true false null"
JAVA_KEYS = SHARED + """ enum interface extends implements public private protected static final void int long short byte
char float double boolean throws super abstract synchronized volatile transient native instanceof var assert"""
CSHARP_KEYS = SHARED + """ enum interface struct public private protected internal static const void int long short byte sbyte
uint ulong ushort char float double decimal bool string object base virtual override abstract sealed readonly namespace is as
in out ref params foreach lock unchecked checked unsafe fixed stackalloc sizeof typeof delegate event operator implicit
explicit extern goto volatile var"""
CPP_KEYS = SHARED + """ enum struct union public private protected static const constexpr void int long short char float double
bool unsigned signed auto virtual override template typename namespace using operator friend inline delete sizeof typedef
extern goto volatile mutable explicit noexcept nullptr static_cast dynamic_cast reinterpret_cast const_cast"""
JS_KEYS = SHARED + " extends super const let var function typeof instanceof in delete void async await yield export"
PY_KEYS = """and as assert async await break class continue def del elif else except False finally for from global if import
in is lambda None nonlocal not or pass raise return True try while with yield""".split()
SQL_KEYS = """select from where and or not in is null join left right inner outer full cross on group by order having as
union all distinct insert into values update set delete create table view case when then else end between like exists
asc desc limit offset with over partition count sum avg min max coalesce primary key foreign references int integer
varchar decimal numeric date timestamp begin commit declare if while return procedure function trigger""".split()
KEYS = {"python": set(PY_KEYS), "sql": set(SQL_KEYS), "java": set(JAVA_KEYS.split()), "csharp": set(CSHARP_KEYS.split()),
        "cpp": set(CPP_KEYS.split()), "javascript": set(JS_KEYS.split())}
LANGUAGES = {"java": "Java", "csharp": "C#", "cpp": "C++", "javascript": "JavaScript or TypeScript", "python": "Python",
             "sql": "SQL"}

NUMBER = r"(?P<num>0[xX][0-9a-fA-F_]+[uUlL]*|(?:\d[\d_]*)?\.?\d[\d_]*(?:\.(?!\w))?(?:[eE][+-]?\d+)?[fFdDlLuUmM]{0,3}\b)"
NAME = r"(?P<id>[^\W\d][\w$]*|[$@][\w$]+)"
OPS = (r"(?P<op>>>>=|<<=|>>=|\*\*=|===|!==|\.\.\.|->|=>|::|==|!=|<=|>=|&&|\|\||\+\+|--|\+=|-=|\*=|/=|%=|&=|\|=|\^=|<>|:=|\?\?"
       r"|<<|\*\*|//|[^\s\w])")
C_LIKE = re.compile(r"(?P<com>//[^\n]*|/\*.*?(?:\*/|\Z))|(?P<str>\"\"\".*?(?:\"\"\"|\Z)|`[^`]*(?:`|\Z)|[@$]{0,2}\"(?:\\.|[^\"\\\n])*\"?"
                    r"|'(?:\\.|[^'\\\n])*'?)|" + NUMBER + "|" + NAME + "|" + OPS, re.S)
PYTHON = re.compile(r"(?P<com>\#[^\n]*|\"\"\".*?(?:\"\"\"|\Z)|'''.*?(?:'''|\Z))|(?P<str>[rRbBfFuU]{0,2}(?:\"(?:\\.|[^\"\\\n])*\"?"
                    r"|'(?:\\.|[^'\\\n])*'?))|" + NUMBER + "|" + NAME + "|" + OPS, re.S)
SQL = re.compile(r"(?P<com>--[^\n]*|/\*.*?(?:\*/|\Z))|(?P<str>'(?:''|[^'])*(?:'|\Z))|" + NUMBER + "|" + NAME + "|" + OPS, re.S)
IMPORTS = re.compile(r"\s*(import\b|package\b|using\s+[\w.]+\s*;|#\s*include\b|from\s+[\w.]+\s+import\b)")


@dataclass(slots=True)
class Token:
    norm: str   # what is compared: names, numbers and texts become placeholders
    text: str
    kind: str
    line: int
    file: int


def read(text: str, language: str, file: int = 0) -> tuple[list[Token], list[Token]]:
    pattern = {"python": PYTHON, "sql": SQL}.get(language, C_LIKE)
    keys = KEYS[language]
    skip = {n for n, line in enumerate(text.split("\n"), 1) if IMPORTS.match(line)}
    code, comments = [], []
    line, at = 1, 0
    for m in pattern.finditer(text):
        line += text.count("\n", at, m.start())
        at = m.start()
        kind, value = m.lastgroup, m[0]
        if kind == "com":
            comments.append(Token("", value, kind, line, file))
            continue
        if line in skip:
            continue
        low = value.lower() if language == "sql" else value
        if kind == "id" and low in keys:
            kind, norm = "key", low
        else:
            norm = {"id": "I", "num": "0", "str": '"'}.get(kind, intern(value))
        code.append(Token(norm, intern(value), kind, line, file))
    return code, comments
