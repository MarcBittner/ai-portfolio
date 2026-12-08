"""A simulated Linux desktop: one browser app, one terminal, a tiny filesystem.

The app ("LedgerDesk") comes in four versions that move or rename the same
controls. Everything is deterministic and side-effect free: the shell is a
dict-backed model, nothing is executed on the host.
"""
from __future__ import annotations

import copy
import posixpath
from html import escape

VARIANTS = ("base", "renamed", "moved", "menu")
W, H = 800, 460
HOME = "/home/agent"
REPORT = "month,revenue\n2026-04,1200\n2026-05,1350\n2026-06,1280\n2026-07,1490\n2026-08,1555\n"

LAYOUT = {
    "base": {
        "login": {"user": ("Username", 60, 110), "pass": ("Password", 60, 160), "go": ("Sign in", 60, 214, 120)},
        "export": ("Export report", 380, 100),
    },
    "renamed": {
        "login": {"user": ("Account name", 60, 130), "pass": ("Secret", 60, 184), "go": ("Log in", 200, 240, 100)},
        "export": ("Download report", 400, 180),
    },
    "moved": {
        "login": {"user": ("Username", 60, 170), "pass": ("Password", 60, 222), "go": ("Sign in", 320, 274, 120)},
        "export": ("Export report", 60, 370),
    },
    "menu": {
        "login": {"user": ("Username", 60, 110), "pass": ("Password", 60, 160), "go": ("Sign in", 60, 214, 120)},
        "export": ("Export report", 380, 138),
    },
}


def new_state() -> dict:
    return {
        "page": "login",
        "session": False,
        "fields": {"user": "", "pass": ""},
        "focus": None,
        "menu_open": False,
        "toast": "",
        "dirs": [HOME, f"{HOME}/Downloads"],
        "files": {f"{HOME}/notes.txt": "todo: reconcile august\n"},
        "term": ["agent@screen:~$ "],
        "term_input": "",
    }


def _node(role, name, x, y, w, h, **kw):
    return {"role": role, "name": name, "x": x, "y": y, "w": w, "h": h, **kw}


def nodes(state: dict, variant: str) -> list[dict]:
    lay = LAYOUT[variant]
    out = [_node("window", "LedgerDesk (browser)", 16, 16, 520, 420, interactive=False),
           _node("window", "Terminal", 548, 16, 236, 420, interactive=False)]
    if state["page"] == "login":
        lg = lay["login"]
        out.append(_node("heading", "LedgerDesk sign in", 40, 56, 300, 24, interactive=False))
        for key, role in (("user", "textbox"), ("pass", "textbox")):
            name, x, y = lg[key]
            val = state["fields"][key]
            out.append(_node(role, name, x, y, 280, 32, value="•" * len(val) if key == "pass" else val,
                             focused=state["focus"] == key, interactive=True))
        name, x, y, w = lg["go"]
        out.append(_node("button", name, x, y, w, 36, interactive=True))
    else:
        out.append(_node("heading", "Monthly report", 40, 56, 300, 24, interactive=False))
        out.append(_node("button", "Sign out", 440, 52, 80, 28, interactive=True))
        out.append(_node("link", "Settings", 40, 96, 70, 24, interactive=True))
        for i, row in enumerate(REPORT.strip().splitlines()[1:]):
            out.append(_node("cell", row.replace(",", "  "), 40, 200 + 26 * i, 300, 22, interactive=False))
        name, x, y = lay["export"]
        if variant == "menu":
            out.append(_node("button", "More actions", 480, 100, 34, 34, interactive=True,
                             haspopup=True, expanded=state["menu_open"]))
            if state["menu_open"]:
                out.append(_node("menuitem", name, x, y, 130, 30, interactive=True))
                out.append(_node("menuitem", "Print", x, y + 32, 130, 30, interactive=True))
        else:
            out.append(_node("button", name, x, y, 130, 34, interactive=True))
    if state["toast"]:
        out.append(_node("status", state["toast"], 40, 400, 400, 24, interactive=False))
    out.append(_node("terminal", "Terminal", 556, 44, 220, 384, interactive=True,
                     value=state["term_input"], focused=state["focus"] == "term"))
    for i, n in enumerate(out):
        n["id"] = f"n{i}"
    return out


def hit(state: dict, variant: str, x: float, y: float) -> dict | None:
    for n in reversed(nodes(state, variant)):
        if n["interactive"] and n["x"] <= x <= n["x"] + n["w"] and n["y"] <= y <= n["y"] + n["h"]:
            return n
    return None


def _abs(path: str, cwd: str = HOME) -> str:
    if path.startswith("~"):
        path = HOME + path[1:]
    return posixpath.normpath(path if path.startswith("/") else posixpath.join(cwd, path))


def shell(state: dict, line: str) -> str:
    parts = line.split()
    if not parts:
        return ""
    cmd, args = parts[0], [a for a in parts[1:] if not a.startswith("-")]
    flags = [a for a in parts[1:] if a.startswith("-")]
    files, dirs = state["files"], state["dirs"]
    if cmd == "pwd":
        return HOME
    if cmd == "ls":
        d = _abs(args[0]) if args else HOME
        if d not in dirs:
            return f"ls: cannot access '{args[0] if args else d}': No such file or directory"
        names = {p[len(d) + 1:].split("/")[0] for p in list(files) + dirs if p.startswith(d + "/")}
        return "  ".join(sorted(names))
    if cmd == "mkdir" and args:
        p = _abs(args[0])
        parent = posixpath.dirname(p)
        if parent not in dirs and "-p" not in flags:
            return f"mkdir: cannot create directory '{args[0]}': No such file or directory"
        while p not in dirs and p != "/":
            dirs.append(p)
            p = posixpath.dirname(p)
        return ""
    if cmd in ("mv", "cp") and len(args) == 2:
        src, dst = _abs(args[0]), _abs(args[1])
        if src not in files:
            return f"{cmd}: cannot stat '{args[0]}': No such file or directory"
        if dst in dirs:
            dst = posixpath.join(dst, posixpath.basename(src))
        if posixpath.dirname(dst) not in dirs:
            return f"{cmd}: cannot create '{args[1]}': No such file or directory"
        files[dst] = files[src]
        if cmd == "mv":
            del files[src]
        return ""
    if cmd in ("cat", "wc", "head") and args:
        p = _abs(args[-1])
        if p not in files:
            return f"{cmd}: {args[-1]}: No such file or directory"
        body = files[p]
        if cmd == "cat":
            return body.rstrip("\n")
        if cmd == "wc":
            return f"{len(body.splitlines())} {args[-1]}"
        return "\n".join(body.splitlines()[:3])
    return f"{cmd}: command not found or not allowed in this sandbox"


def act(state: dict, variant: str, action: dict) -> dict:
    """Apply one low-level action; returns {ok, note, out?}. Mutates state."""
    kind = action.get("type")
    if kind == "click":
        n = hit(state, variant, action["x"], action["y"])
        state["focus"] = None
        state["toast"] = ""
        if not n:
            return {"ok": True, "note": "clicked empty space", "hit": None}
        lg = LAYOUT[variant]["login"]
        if n["role"] == "textbox" and n["name"] == lg["user"][0]:
            state["focus"] = "user"
        elif n["role"] == "textbox" and n["name"] == lg["pass"][0]:
            state["focus"] = "pass"
        elif n["role"] == "terminal":
            state["focus"] = "term"
        elif n["name"] == lg["go"][0] and state["page"] == "login":
            f = state["fields"]
            if (f["user"], f["pass"]) == ("demo", "demo"):
                state.update(page="dashboard", session=True)
                state["fields"] = {"user": "", "pass": ""}
            else:
                state["toast"] = "Invalid credentials"
        elif n["name"] == "Sign out":
            state.update(page="login", session=False, menu_open=False)
        elif n["name"] == "More actions":
            state["menu_open"] = not state["menu_open"]
        elif n["name"] == LAYOUT[variant]["export"][0] and state["page"] == "dashboard":
            state["files"][f"{HOME}/Downloads/report.csv"] = REPORT
            state["toast"] = "Saved report.csv to Downloads"
            state["menu_open"] = False
        return {"ok": True, "note": f"clicked {n['role']} '{n['name']}'", "hit": n["name"]}
    if kind == "type":
        text = str(action.get("text", ""))[:200]
        focus = state["focus"]
        if focus in ("user", "pass"):
            state["fields"][focus] = text
            return {"ok": True, "note": f"typed into {focus} field"}
        if focus == "term":
            state["term"][-1] += text
            out = shell(state, text) if action.get("submit") else ""
            if action.get("submit"):
                state["term"] += ([out] if out else []) + ["agent@screen:~$ "]
                state["term"] = state["term"][-14:]
            return {"ok": True, "note": f"terminal: {text}", "out": out}
        return {"ok": False, "note": "nothing focused; keystrokes dropped"}
    return {"ok": False, "note": f"unknown action {kind!r}"}


def snapshot(state: dict) -> dict:
    return copy.deepcopy(state)


def svg(state: dict, variant: str) -> str:
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
             f'font-family="DejaVu Sans, sans-serif" font-size="13">',
             f'<rect width="{W}" height="{H}" fill="#2b3a4a"/>',
             '<rect x="16" y="16" width="520" height="420" rx="6" fill="#f6f7f9" stroke="#8a99a8"/>',
             '<rect x="16" y="16" width="520" height="28" rx="6" fill="#d7dde4"/>',
             '<text x="28" y="35" fill="#334">LedgerDesk - browser</text>',
             '<rect x="548" y="16" width="236" height="420" rx="6" fill="#14181c" stroke="#8a99a8"/>',
             '<text x="560" y="35" fill="#9fb">Terminal</text>']
    for i, line in enumerate(state["term"][-14:]):
        parts.append(f'<text x="556" y="{64 + 18 * i}" fill="#cfe8d6" font-size="11">{escape(line[:32])}</text>')
    for n in nodes(state, variant):
        if n["role"] in ("window", "terminal", "cell"):
            if n["role"] == "cell":
                parts.append(f'<text x="{n["x"]}" y="{n["y"] + 16}" fill="#223">{escape(n["name"])}</text>')
            continue
        x, y, w, h, name = n["x"], n["y"], n["w"], n["h"], escape(n["name"])
        if n["role"] == "heading":
            parts.append(f'<text x="{x}" y="{y + 18}" font-size="18" font-weight="bold" fill="#123">{name}</text>')
        elif n["role"] == "status":
            parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4" fill="#dff5e1" stroke="#7bb985"/>'
                         f'<text x="{x + 8}" y="{y + 17}" fill="#164">{name}</text>')
        elif n["role"] == "textbox":
            val = escape(n.get("value", ""))
            stroke = "#2f6fdd" if n.get("focused") else "#99a"
            parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#fff" stroke="{stroke}" stroke-width="2"/>'
                         f'<text x="{x + 6}" y="{y + 21}" fill="#223">{val or ""}</text>'
                         f'<text x="{x}" y="{y - 4}" font-size="11" fill="#556">{name}</text>')
        elif n["role"] == "link":
            parts.append(f'<text x="{x}" y="{y + 16}" fill="#2f6fdd" text-decoration="underline">{name}</text>')
        else:
            label = "..." if n.get("haspopup") else name
            parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="5" fill="#2f6fdd"/>'
                         f'<text x="{x + w / 2}" y="{y + h / 2 + 5}" fill="#fff" text-anchor="middle">{label}</text>')
    parts.append('<rect x="0" y="440" width="800" height="20" fill="#1c2733"/>'
                 '<text x="10" y="454" fill="#aab" font-size="11">simulated desktop - no real VM</text>')
    parts.append("</svg>")
    return "".join(parts)
