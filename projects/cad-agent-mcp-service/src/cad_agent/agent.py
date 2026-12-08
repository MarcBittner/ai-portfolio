"""Design agent: turns a plain-language brief into a part by calling MCP tools.

Code decides (spec parsing, DFM repair, mass budget, infeasibility); the model only
extracts a spec from free-form briefs (grounded against the brief text) and phrases the
summary (every number it states must come from the tool results).
"""

import json
import math
import re

from cad_agent import llm
from cad_agent.mcp import InProcessClient
from cad_agent.service import Service

NUMBER = r"(\d+(?:\.\d+)?)"
WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "six": 6, "eight": 8}
MATERIAL_WORDS = {"alumin": "aluminum-6061", "steel": "steel-1018", "titanium": "titanium-6al4v",
                  "abs": "abs", "plastic": "abs"}
MAX_REPAIRS = 8
MIN_REPAIR_THICKNESS = 2.0


def parse_brief(text: str) -> dict:
    low = text.lower()
    spec: dict = {"material_pinned": False, "qty": 1}
    m = re.search(rf"{NUMBER}\s*[x×]\s*{NUMBER}\s*[x×]\s*{NUMBER}", low)
    if m:
        spec.update(shape="box", length=float(m[1]), width=float(m[2]), thickness=float(m[3]))
    elif re.search(r"\b(round|disc|disk|flange|cylind\w*)\b", low):
        r = re.search(rf"radius\s*{NUMBER}", low)
        d = re.search(rf"diameter\s*{NUMBER}|{NUMBER}\s*mm\s+across", low)
        t = re.search(rf"{NUMBER}\s*mm\s*thick", low)
        if (r or d) and t:
            spec.update(shape="cylinder", radius=float(r[1]) if r else float(d[1] or d[2]) / 2,
                        thickness=float(t[1]))
    for word, mat in MATERIAL_WORDS.items():
        if word in low:
            spec.update(material=mat, material_pinned=True)
            break
    spec.setdefault("material", "aluminum-6061")
    h = re.search(rf"(one|two|three|four|six|eight|\d+)\s+{NUMBER}\s*mm\s+holes?", low)
    if not h:
        h = re.search(rf"(a|an)\s+{NUMBER}\s*mm\s+hole", low)
    if h:
        count = 1 if h[1] in ("a", "an") else WORDS.get(h[1]) or int(h[1])
        layout = ("center" if re.search(r"cent(er|re)|middle", low) else
                  "row" if re.search(r"\brow\b|evenly|along", low) else
                  "corners" if count == 4 or "corner" in low else "row")
        if count == 1:
            layout = "center"
        ins = re.search(rf"inset\s*{NUMBER}", low)
        spec["holes"] = {"count": count, "dia": float(h[2]), "layout": layout,
                         "inset": float(ins[1]) if ins else None}
    mm = re.search(rf"(?:under|below|at most|max(?:imum)?|less than|<=?)\s*{NUMBER}\s*g\b", low)
    if mm:
        spec["mass_max_g"] = float(mm[1])
    q = re.search(r"(?:qty|quantity)\s*(\d+)|(\d+)\s*(?:pieces|pcs|parts|units)", low)
    if q:
        spec["qty"] = int(q[1] or q[2])
    return spec


def complete(spec: dict) -> bool:
    return spec.get("shape") in ("box", "cylinder") and "thickness" in spec and (
        ("length" in spec and "width" in spec) if spec["shape"] == "box" else "radius" in spec)


EXTRACT_SYSTEM = (
    "Extract a CAD part spec from the request. Reply with ONLY a JSON object with keys: "
    "shape (box|cylinder), length, width, radius, thickness (all mm, numbers), material "
    "(aluminum|steel|titanium|plastic), hole_count, hole_dia (mm), hole_layout "
    "(center|corners|row), mass_max_g. Compact single line, no whitespace; omit keys the "
    "request does not state.")


def llm_spec(text: str, visitor: str) -> tuple[dict | None, dict | None, str]:
    res = llm.chat(EXTRACT_SYSTEM, text, visitor, max_tokens=110)
    if res is None:
        return None, None, llm.last_error or "gateway unavailable"
    m = re.search(r"\{.*\}", res["text"], re.S)
    try:
        raw = json.loads(m[0]) if m else None
    except ValueError:
        raw = None
    if not isinstance(raw, dict):
        return None, res, "reply was not a JSON object"
    grounded = {x.rstrip("0").rstrip(".") if "." in x else x
                for x in re.findall(r"\d+(?:\.\d+)?", text)}
    spec: dict = {"material_pinned": False, "qty": 1}
    for key in ("length", "width", "radius", "thickness", "mass_max_g"):
        v = raw.get(key)
        if isinstance(v, int | float) and not isinstance(v, bool):
            token = f"{v:g}"
            if token not in grounded and not (key == "radius" and f"{2 * v:g}" in grounded):
                return None, res, f"{key}={token} does not appear in the brief"
            spec[key] = float(v)
    if raw.get("shape") in ("box", "cylinder"):
        spec["shape"] = raw["shape"]
    for word, mat in MATERIAL_WORDS.items():
        if word in str(raw.get("material", "")).lower():
            spec.update(material=mat, material_pinned=True)
    spec.setdefault("material", "aluminum-6061")
    n, d = raw.get("hole_count"), raw.get("hole_dia")
    if isinstance(n, int) and isinstance(d, int | float) and 0 < n <= 16 and 0 < d < 100:
        if f"{d:g}" not in grounded:
            return None, res, f"hole_dia={d:g} does not appear in the brief"
        layout = raw.get("hole_layout") if raw.get("hole_layout") in (
            "center", "corners", "row") else "center"
        spec["holes"] = {"count": n, "dia": float(d), "layout": layout, "inset": None}
    return spec, res, "ok"


def layout_points(spec: dict, inset: float) -> list[tuple[float, float]]:
    h = spec["holes"]
    n, shape = h["count"], spec["shape"]
    L = spec["length"] if shape == "box" else 2 * spec["radius"]
    W = spec["width"] if shape == "box" else 2 * spec["radius"]
    if h["layout"] == "center":
        return [(L / 2, W / 2)] * min(n, 1)
    if h["layout"] == "corners":
        if shape == "box":
            return [(inset, inset), (L - inset, inset), (inset, W - inset), (L - inset, W - inset)]
        r = spec["radius"]
        k = (r - inset) / math.sqrt(2)
        return [(r + sx * k, r + sy * k) for sx in (-1, 1) for sy in (-1, 1)]
    if n == 1:
        return [(L / 2, W / 2)]
    return [(inset + i * (L - 2 * inset) / (n - 1), W / 2) for i in range(n)]


def _numbers(text: str) -> set[str]:
    return {f"{float(x):g}" for x in re.findall(r"\d+(?:\.\d+)?", text)}


def design(svc: Service, principal, brief: str, provider: str = "offline",
           visitor: str = "") -> dict:
    client = InProcessClient(svc, principal)
    out: dict = {"brief": brief, "steps": [], "repairs": [], "scripts_run": 0, "provider": provider}
    spec = parse_brief(brief)
    out["spec_source"] = "rules"
    if not complete(spec) and provider == "gateway":
        got, res, why = llm_spec(brief, visitor)
        if got and complete(got):
            spec, out["spec_source"] = got, "model, grounded against the brief"
            out["model"] = {"tier": res["tier"], "label": res["label"]}
        else:
            out["spec_source"] = f"rules only (model spec rejected: {why})"
    out["spec"] = spec
    if not complete(spec):
        out.update(status="needs-clarification",
                   reason="could not find the part dimensions; give length x width x thickness "
                          "(box) or radius and thickness (round)")
        return out

    def step(tool: str, **args) -> tuple[dict, bool]:
        res, err = client.call(tool, **args)
        brief_res = {k: v for k, v in res.items() if k != "svg"}
        out["steps"].append({"tool": tool, "args": args, "ok": not err, "result": brief_res})
        return res, err

    holes = spec.get("holes")
    inset = holes["inset"] if holes and holes.get("inset") else (holes["dia"] / 2 + 1.0 if holes else 0)
    thickness, material = spec["thickness"], spec["material"]
    findings: list[dict] = []
    props: dict = {}
    pid = ""
    for _ in range(MAX_REPAIRS + 1):
        base = {"name": "bracket", "shape": spec["shape"], "thickness": thickness,
                "material": material}
        base.update({"length": spec["length"], "width": spec["width"]} if spec["shape"] == "box"
                    else {"radius": spec["radius"]})
        res, err = step("create_part", **base)
        if err:
            return {**out, "status": "invalid", "reason": res.get("error", "create failed")}
        pid = res["part_id"]
        if holes:
            for x, y in layout_points(spec, inset):
                res, err = step("add_hole", part_id=pid, x=round(x, 3), y=round(y, 3),
                                dia=holes["dia"])
                if err:
                    return {**out, "status": "invalid", "reason": res.get("error")}
        dfm, _ = step("check_dfm", part_id=pid)
        findings = dfm["findings"]
        props, _ = step("get_properties", part_id=pid)
        over = spec.get("mass_max_g") and props["mass_g"] > spec["mass_max_g"]
        if not findings and not over:
            break
        rules = {f["rule"] for f in findings}
        if over and not spec["material_pinned"] and material != "aluminum-6061":
            material = "aluminum-6061"
            out["repairs"].append(f"mass {props['mass_g']} g over budget: switched to {material}")
        elif over and thickness > MIN_REPAIR_THICKNESS:
            new = max(MIN_REPAIR_THICKNESS, round(thickness * 0.75, 2))
            out["repairs"].append(f"mass {props['mass_g']} g over {spec['mass_max_g']} g: "
                                  f"thickness {thickness} -> {new} mm")
            thickness = new
        elif rules & {"min-wall", "min-web"} and holes and holes["layout"] != "center":
            new = round(inset + 0.5, 2)
            out["repairs"].append(f"wall too thin: hole inset {inset} -> {new} mm")
            inset = new
        elif "hole-depth-ratio" in rules and thickness > MIN_REPAIR_THICKNESS:
            new = max(MIN_REPAIR_THICKNESS, round(thickness * 0.75, 2))
            out["repairs"].append(f"hole too deep for its diameter: thickness -> {new} mm")
            thickness = new
        else:
            reason = ("; ".join(f["detail"] for f in findings) if findings else
                      f"mass {props['mass_g']} g exceeds the {spec['mass_max_g']} g budget even at "
                      f"{thickness} mm thickness")
            return {**out, "status": "infeasible", "reason": reason, "findings": findings,
                    "properties": props}
    else:
        return {**out, "status": "infeasible", "reason": "repair loop did not converge",
                "findings": findings, "properties": props}
    quote, _ = step("quote", part_id=pid, qty=spec["qty"])
    drawing, _ = step("render_svg", part_id=pid)
    out.update(status="designed", part_id=pid, properties=props, quote=quote, svg=drawing["svg"],
               findings=findings)
    out["narrative"] = narrate(out, spec, visitor if provider == "gateway" else None)
    return out


def facts(out: dict, spec: dict) -> str:
    p, q = out["properties"], out["quote"]
    dims = " x ".join(f"{v:g}" for v in p["bbox_mm"])
    parts = [f"Part {dims} mm in {p['material']}, {p['holes']} holes, mass {p['mass_g']} g, "
             f"DFM check passed, quote {q['unit_usd']} USD each for {q['qty']}."]
    if spec.get("mass_max_g"):
        parts.append(f"Mass budget {spec['mass_max_g']} g.")
    parts += [f"Repair: {r}." for r in out["repairs"]]
    return " ".join(parts)


def narrate(out: dict, spec: dict, visitor: str | None) -> dict:
    text = facts(out, spec)
    det = {"text": text, "source": "deterministic", "label": "assembled by code from tool results"}
    if visitor is None:
        return det
    res = llm.chat("Write two short sentences summarizing this CAD design for an engineer. "
                   "Use only the numbers given.", text, visitor, max_tokens=90)
    if res is None:
        return {**det, "label": f"{llm.last_error or 'gateway unavailable'}; text assembled by code"}
    extra = _numbers(res["text"]) - _numbers(text)
    if extra:
        return {**det, "label": f"model text rejected (unverified number {sorted(extra)[0]}); "
                                "text assembled by code", "tier": res["tier"]}
    return {"text": res["text"].strip(), "source": f"gateway:{res['tier']}", "label": res["label"],
            "tier": res["tier"], "numbers_verified": True}


