"""Match one parsed spec against the catalog. Pure code: every outcome is reproducible."""
from __future__ import annotations

from . import guard
from .catalog import BY_ID, CATALOG, Sku
from .parser import Spec, parse

REVIEW_BELOW = 0.75
_FAMILY = {"socket": "SHCS", "nut": "NUT", "washer": "WASHER"}
_FIELDS = ("kind", "thread", "length", "grade", "finish")


def _family(sp: Spec) -> str | None:
    if sp.kind in _FAMILY:
        return _FAMILY[sp.kind]
    if sp.kind == "hex_bolt":
        return "HHCS" if sp.system != "inch" else "HEXBOLT"
    return None


def _thread_ok(s: Sku, sp: Spec) -> bool:
    if sp.thread is None:
        return True
    if sp.system == "metric":
        base, _, pitch = s.thread.partition("x")
        return base == sp.thread and (sp.pitch is None or float(pitch) == float(sp.pitch))
    return s.thread == sp.thread


def _filter(sp: Spec, skip: str | None = None) -> list[Sku]:
    fam = _family(sp)
    out = []
    for s in CATALOG:
        if skip != "kind" and fam and s.family != fam:
            continue
        if skip != "thread" and not _thread_ok(s, sp):
            continue
        if skip != "length" and sp.length is not None and s.length is not None and s.length != sp.length:
            continue
        if skip != "length" and sp.length is not None and s.length is None:
            continue
        if skip != "grade" and sp.grade and s.grade != sp.grade:
            continue
        if skip != "finish" and sp.finish and s.finish != sp.finish:
            continue
        out.append(s)
    return out


def _specified(sp: Spec) -> int:
    return sum(getattr(sp, f) is not None for f in _FIELDS)


def _sku_view(s: Sku) -> dict:
    return {"id": s.id, "label": s.label, "price": s.price, "stock": s.stock, "grade": s.grade, "finish": s.finish}


def match_line(line: str) -> dict:
    g = guard.check(line)
    if g:
        return {"text": line, "class": "refuse", "spec": None, "candidates": [], "sku": None, "confidence": None,
                "explain": g["message"], "guard": g["reason"], "review": True}
    sp = parse(line)
    cands = _filter(sp)
    spec = sp.dict()
    base = {"text": line, "spec": spec, "guard": None}
    if sp.thread is None:
        return {**base, "class": "ambiguous", "sku": None, "candidates": [_sku_view(s) for s in cands[:6]],
                "confidence": 0.0, "review": True,
                "explain": "No thread size found (needs something like M8 or 3/8-16), so no SKU can be chosen."}
    if not cands:
        near = []
        for field in ("length", "finish", "grade", "kind"):
            near += [s for s in _filter(sp, skip=field) if s not in near]
        near = [s for s in near if _thread_ok(s, sp)][:3]
        why = _no_match_reason(sp, bool(near))
        return {**base, "class": "no_match", "sku": None, "candidates": [_sku_view(s) for s in near],
                "confidence": 0.1, "review": True, "explain": why}
    if len(cands) == 1:
        s = cands[0]
        conf = round(min(0.99, 0.5 + 0.1 * _specified(sp)), 2)
        inferred = [f for f, v in (("grade", sp.grade), ("finish", sp.finish)) if v is None]
        why = f"Exactly one catalog SKU satisfies every field read from the line ({_specified(sp)} of 5 specified)."
        if inferred:
            why += f" Not stated, taken from the only SKU left: {', '.join(inferred)}."
        return {**base, "class": "matched", "sku": s.id, "candidates": [_sku_view(s)], "confidence": conf,
                "review": conf < REVIEW_BELOW, "explain": why}
    return {**base, "class": "ambiguous", "sku": None, "candidates": [_sku_view(s) for s in cands[:6]],
            "confidence": round(0.8 / len(cands), 2), "review": True,
            "explain": f"{len(cands)} SKUs fit what the line says; it does not say which grade, finish or length is wanted."}


def _no_match_reason(sp: Spec, has_near: bool) -> str:
    in_catalog = any(_thread_ok(s, Spec(thread=sp.thread, system=sp.system)) for s in CATALOG)
    if not in_catalog:
        if sp.pitch:
            return f"Thread {sp.thread} x {sp.pitch} is not stocked (catalog carries coarse pitch only)."
        return f"Thread size {sp.thread} is not in the catalog."
    if sp.pitch and not any(_thread_ok(s, Spec(thread=sp.thread, system=sp.system, pitch=sp.pitch)) for s in CATALOG):
        return f"{sp.thread} at pitch {sp.pitch} is not stocked (catalog carries coarse pitch only)."
    return "No SKU has that exact combination." + (" Closest stocked alternatives are listed." if has_near else "")


def sku_exists(sku_id: str) -> bool:
    return sku_id in BY_ID
