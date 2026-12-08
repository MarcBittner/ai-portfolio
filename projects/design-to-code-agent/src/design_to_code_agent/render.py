"""Server-side render of the tree into sandboxed preview HTML."""

from __future__ import annotations

from html import escape

from .jsx import Node

CSS = """
:root{--brand:#4f46e5;--ink:#1f2430;--muted:#6b7280;--line:#e3e6ee;--bg:#f7f8fb}
*{box-sizing:border-box}body{margin:0;font:15px/1.5 system-ui,sans-serif;color:var(--ink);background:var(--bg)}
.page{display:flex;flex-direction:column;gap:18px;padding:14px}
.navbar{display:flex;justify-content:space-between;align-items:center;padding:6px 4px;border-bottom:1px solid var(--line)}
.navbar b{font-size:17px}
.hero{display:flex;flex-direction:column;align-items:flex-start;gap:8px;padding:18px 4px}
.row{display:flex;flex-wrap:wrap}.gap-1{gap:4px}.gap-2{gap:8px}.gap-3{gap:12px}.gap-4{gap:16px}
.gap-5{gap:20px}.gap-6{gap:24px}.gap-7{gap:28px}.gap-8{gap:32px}
.card{flex:1;min-width:150px;background:#fff;border:1px solid var(--line);border-radius:12px;padding:14px;
display:flex;flex-direction:column;gap:6px;align-items:flex-start;position:relative}
.card.elevated{box-shadow:0 6px 18px rgba(30,30,60,.12)}.card.accent{border-color:var(--brand);background:#f1f0ff}
.card.muted{background:#f0f1f5}
h1,h2,h3{margin:0}h1{font-size:28px}h2{font-size:20px}h3{font-size:16px}
.muted{color:var(--muted)}.accent{color:var(--brand)}p{margin:0}.size-sm{font-size:12px}.size-lg{font-size:18px}
.btn{font:inherit;border-radius:8px;padding:8px 14px;border:1px solid var(--brand);cursor:default}
.btn.primary{background:var(--brand);color:#fff}.btn.secondary{background:#fff;color:var(--brand)}
.btn.ghost{background:transparent;border-color:transparent;color:var(--brand)}
.btn.sm{padding:4px 9px;font-size:12px}.btn.lg{padding:12px 22px;font-size:17px}.btn[disabled]{opacity:.45}
.badge{font-size:11px;font-weight:600;padding:2px 8px;border-radius:99px}
.badge.info{background:#dbeafe;color:#1e40af}.badge.success{background:#dcfce7;color:#166534}
.badge.warn{background:#fef3c7;color:#92400e}
input{font:inherit;padding:7px 10px;border:1px solid var(--line);border-radius:8px;min-width:220px}
footer{border-top:1px solid var(--line);padding-top:8px}
.locked{outline:1px dashed #b45309;outline-offset:2px}
.changed{outline:2px solid #16a34a;outline-offset:2px;background-clip:padding-box}
"""


def _cls(*parts: str) -> str:
    return " ".join(p for p in parts if p)


def _render(n: Node, changed: set[str], locked: bool) -> str:
    here = locked or n.props.get("owner") == "engineering"
    base = _cls("locked" if here else "", "changed" if n.id in changed else "")
    attr = f' data-node="{escape(n.id)}"' + (' title="owned by engineering"' if here else "")
    inner = "".join(escape(c) if isinstance(c, str) else _render(c, changed, here) for c in n.children)
    p = n.props
    tone = str(p.get("tone", ""))
    tone = "" if tone == "default" else tone
    if n.tag == "Page":
        return f'<div class="{_cls("page", base)}"{attr}>{inner}</div>'
    if n.tag == "Navbar":
        return (
            f'<header class="{_cls("navbar", base)}"{attr}><b>{escape(str(p.get("brand", "")))}</b>'
            f"<span>{inner}</span></header>"
        )
    if n.tag == "Hero":
        return f'<section class="{_cls("hero", base)}"{attr}>{inner}</section>'
    if n.tag == "Row":
        row = _cls("row", "gap-" + str(p.get("gap", 2)), base)
        return f'<div class="{row}"{attr}>{inner}</div>'
    if n.tag == "Card":
        cls = _cls("card", tone, "elevated" if p.get("elevated") else "", base)
        return f'<div class="{cls}"{attr}>{inner}</div>'
    if n.tag == "Heading":
        lv = int(p.get("level", 2))
        return f'<h{lv} class="{_cls(tone, base)}"{attr}>{inner}</h{lv}>'
    if n.tag == "Text":
        return f'<p class="{_cls(tone, "size-" + str(p["size"]) if "size" in p else "", base)}"{attr}>{inner}</p>'
    if n.tag == "Button":
        cls = _cls("btn", str(p.get("variant", "secondary")), str(p.get("size", "md")), base)
        return f'<button class="{cls}"{"" if not p.get("disabled") else " disabled"}{attr}>{inner}</button>'
    if n.tag == "Badge":
        return f'<span class="{_cls("badge", str(p.get("tone", "info")), base)}"{attr}>{inner}</span>'
    if n.tag == "Input":
        ph = escape(str(p.get("placeholder", "")))
        return f'<input class="{base}" type="{p.get("type", "text")}" placeholder="{ph}"{attr}>'
    return f'<footer class="{base}"{attr}>{inner}</footer>'


def render_document(root: Node, changed: set[str] | None = None) -> str:
    body = _render(root, changed or set(), False)
    return f"<!doctype html><meta charset=utf-8><style>{CSS}</style>{body}"
