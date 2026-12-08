"""Block tree -> BPMN 2.0 XML (Zeebe extensions + diagram interchange), SVG, and lint."""

import re
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape, quoteattr

CW, RH = 150, 110
SIZE = {"task": (110, 66), "gateway": (46, 46), "event": (34, 34)}
NS = {
    "bpmn": "http://www.omg.org/spec/BPMN/20100524/MODEL",
    "bpmndi": "http://www.omg.org/spec/BPMN/20100524/DI",
    "dc": "http://www.omg.org/spec/DD/20100524/DC",
    "di": "http://www.omg.org/spec/DD/20100524/DI",
    "zeebe": "http://camunda.org/schema/zeebe/1.0",
}


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")[:40] or "x"


def feel(cond: str) -> str:
    m = re.search(r"above (\d+)", cond)
    if m:
        return f"= amount > {m.group(1)}"
    m = re.search(r"up to (\d+)", cond)
    if m:
        return f"= amount <= {m.group(1)}"
    return f"= {slug(cond)}"


def graph(proc: dict) -> dict:
    nodes: dict[str, dict] = {}
    edges: list[dict] = []
    n = [0]

    def node(ntype, col, row, name="", **kw):
        n[0] += 1
        nid = kw.pop("nid", None) or f"N{n[0]}"
        nodes[nid] = {"id": nid, "type": ntype, "name": name, "col": col, "row": row, **kw}
        return nid

    def link(entry, tgt, via=None):
        for src, label in entry:
            edges.append({"src": src, "tgt": tgt, "label": label, "via": via})

    def build(blocks, col, row, entry):
        height = 1
        for b in blocks:
            if b["t"] == "task":
                esc = b.get("esc")
                nid = node("task", col, row, b["name"], nid=b["id"], kind=b["kind"], who=b["who"],
                           esc=esc, guards=b.get("guards"))
                link(entry, nid)
                entry, col = [(nid, None)], col + 1
                if esc:
                    bid = node("boundary", col - 1, row, f"Escalate after {esc} min", attached=nid)
                    eid = node("escalation", col - 1, row + 1, "Supervisor alerted")
                    edges.append({"src": bid, "tgt": eid, "label": None, "via": None})
                    height = max(height, 2)
            else:
                gw = node("gateway", col, row, b["cond"], nid=b["id"], role="split")
                link(entry, gw)
                c1, ex1, h1 = build(b["then"], col + 1, row, [(gw, b["cond"])])
                if b["else"]:
                    c2, ex2, h2 = build(b["else"], col + 1, row + h1, [(gw, "otherwise")])
                    via = None
                else:
                    c2, ex2, h2, via = col + 1, [(gw, "otherwise")], 1, row + h1
                mcol = max(c1, c2)
                mg = node("gateway", mcol, row, "", role="merge")
                for src, label in ex1 + ex2:
                    edges.append({"src": src, "tgt": mg, "label": label,
                                  "via": via if (src == gw and not b["else"]) else None})
                entry, col = [(mg, None)], mcol + 1
                height = max(height, h1 + h2)
        return col, entry, height

    start = node("start", 0, 0, "Start")
    col, entry, height = build(proc["blocks"], 1, 0, [(start, None)])
    end = node("end", col, 0, "End")
    link(entry, end)
    return {"nodes": nodes, "edges": edges, "rows": height, "cols": col + 1}


def box(nd):
    w, h = SIZE["task" if nd["type"] == "task" else "gateway" if nd["type"] == "gateway" else "event"]
    cx, cy = 60 + nd["col"] * CW + 55, 50 + nd["row"] * RH + 33
    if nd["type"] == "boundary":
        cy += 33
    return cx, cy, w, h


def _clip(p, nd, toward):
    cx, cy, w, h = box(nd)
    if abs(toward[0] - p[0]) >= abs(toward[1] - p[1]):
        return (cx + (w / 2 if toward[0] > cx else -w / 2), p[1])
    return (p[0], cy + (h / 2 if toward[1] > cy else -h / 2))


def route(g, e):
    s, t = g["nodes"][e["src"]], g["nodes"][e["tgt"]]
    sx, sy, _, _ = box(s)
    tx, ty, _, _ = box(t)
    if e["via"] is not None:
        vy = 50 + e["via"] * RH + 33
        pts = [(sx, sy), (sx, vy), (tx, vy), (tx, ty)]
    elif s["type"] == "boundary" or abs(sy - ty) < 1:
        pts = [(sx, sy), (tx, ty)]
    elif s["type"] == "gateway" and s.get("role") == "split":
        pts = [(sx, sy), (sx, ty), (tx, ty)]
    else:
        pts = [(sx, sy), (tx, sy), (tx, ty)]
    pts[0] = _clip(pts[0], s, pts[1])
    pts[-1] = _clip(pts[-1], t, pts[-2])
    return pts


def to_xml(proc: dict, name: str = "Process") -> str:
    g = graph(proc)
    pid = "Process_" + slug(name)
    out_of, into = {}, {}
    for i, e in enumerate(g["edges"], 1):
        e["id"] = f"Flow_{i}"
        out_of.setdefault(e["src"], []).append(e)
        into.setdefault(e["tgt"], []).append(e)
    body = []
    for nid, nd in g["nodes"].items():
        t = nd["type"]
        io = "".join(f"<bpmn:incoming>{e['id']}</bpmn:incoming>" for e in into.get(nid, []))
        io += "".join(f"<bpmn:outgoing>{e['id']}</bpmn:outgoing>" for e in out_of.get(nid, []))
        a = f'id="{nid}" name={quoteattr(nd["name"])}'
        if t == "start":
            body.append(f"<bpmn:startEvent {a}>{io}</bpmn:startEvent>")
        elif t == "end":
            body.append(f"<bpmn:endEvent {a}>{io}</bpmn:endEvent>")
        elif t == "escalation":
            body.append(f'<bpmn:endEvent {a}>{io}<bpmn:escalationEventDefinition id="{nid}_d"/></bpmn:endEvent>')
        elif t == "boundary":
            minutes = int(re.search(r"\d+", nd["name"]).group())
            body.append(
                f'<bpmn:boundaryEvent id="{nid}" name={quoteattr(nd["name"])} cancelActivity="false" '
                f'attachedToRef="{nd["attached"]}">{io}<bpmn:timerEventDefinition id="{nid}_d">'
                f"<bpmn:timeDuration>PT{minutes}M</bpmn:timeDuration></bpmn:timerEventDefinition>"
                "</bpmn:boundaryEvent>"
            )
        elif t == "gateway":
            dflt = ""
            if nd["role"] == "split":
                dflt = next((f' default="{e["id"]}"' for e in out_of[nid] if e["label"] == "otherwise"), "")
            body.append(f"<bpmn:exclusiveGateway {a}{dflt}>{io}</bpmn:exclusiveGateway>")
        else:
            ext, tag = "", "userTask"
            if nd["kind"] == "user":
                ext = f'<zeebe:assignmentDefinition candidateGroups={quoteattr(slug(nd["who"]))}/>'
            else:
                tag = "serviceTask"
                typ = "ai-agent" if nd["kind"] == "agent" else slug(nd["name"])
                ext = f'<zeebe:taskDefinition type="{typ}" retries="3"/>'
            body.append(
                f"<bpmn:{tag} {a}><bpmn:extensionElements>{ext}</bpmn:extensionElements>{io}</bpmn:{tag}>"
            )
    for e in g["edges"]:
        s = g["nodes"][e["src"]]
        cond = ""
        if s["type"] == "gateway" and s["role"] == "split" and e["label"] != "otherwise":
            cond = ('<bpmn:conditionExpression xsi:type="bpmn:tFormalExpression">'
                    f"{escape(feel(e['label']))}</bpmn:conditionExpression>")
        lab = f" name={quoteattr(e['label'])}" if e["label"] else ""
        body.append(
            f'<bpmn:sequenceFlow id="{e["id"]}"{lab} sourceRef="{e["src"]}" targetRef="{e["tgt"]}">'
            f"{cond}</bpmn:sequenceFlow>"
        )
    shapes = []
    for nid, nd in g["nodes"].items():
        cx, cy, w, h = box(nd)
        mk = ' isMarkerVisible="true"' if nd["type"] == "gateway" else ""
        shapes.append(
            f'<bpmndi:BPMNShape id="{nid}_di" bpmnElement="{nid}"{mk}>'
            f'<dc:Bounds x="{cx - w / 2:.0f}" y="{cy - h / 2:.0f}" width="{w}" height="{h}"/></bpmndi:BPMNShape>'
        )
    for e in g["edges"]:
        wp = "".join(f'<di:waypoint x="{x:.0f}" y="{y:.0f}"/>' for x, y in route(g, e))
        shapes.append(f'<bpmndi:BPMNEdge id="{e["id"]}_di" bpmnElement="{e["id"]}">{wp}</bpmndi:BPMNEdge>')
    ns = " ".join(f'xmlns:{k}="{v}"' for k, v in NS.items())
    return (
        f'<?xml version="1.0" encoding="UTF-8"?>\n<bpmn:definitions {ns} '
        'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" id="Definitions_1" '
        'targetNamespace="http://bpmn.io/schema/bpmn">'
        f'<bpmn:process id="{pid}" name={quoteattr(name)} isExecutable="true">{"".join(body)}</bpmn:process>'
        f'<bpmndi:BPMNDiagram id="D1"><bpmndi:BPMNPlane id="P1" bpmnElement="{pid}">{"".join(shapes)}'
        "</bpmndi:BPMNPlane></bpmndi:BPMNDiagram></bpmn:definitions>"
    )


def lint(xml: str) -> list[dict]:
    """Structural and governance checks on the generated XML itself, not on the block tree."""
    q = lambda t: "{%s}%s" % (NS["bpmn"], t)  # noqa: E731,UP031
    z = lambda t: "{%s}%s" % (NS["zeebe"], t)  # noqa: E731,UP031
    res = []

    def add(name, ok, detail=""):
        res.append({"check": name, "ok": bool(ok), "detail": detail})

    try:
        root = ET.fromstring(xml)
    except ET.ParseError as e:
        return [{"check": "well-formed XML", "ok": False, "detail": str(e)}]
    proc = root.find(q("process"))
    els = {e.get("id"): e for e in proc if not e.tag.endswith("sequenceFlow")}
    flows = [e for e in proc if e.tag.endswith("sequenceFlow")]
    add("well-formed XML, one executable process", proc.get("isExecutable") == "true")
    starts = [e for e in els.values() if e.tag == q("startEvent")]
    ends = [e for e in els.values() if e.tag == q("endEvent")]
    add("exactly one start event, at least one end event", len(starts) == 1 and len(ends) >= 1)
    ids = {f.get("sourceRef") for f in flows} | {f.get("targetRef") for f in flows}
    add("every flow connects existing elements", all(i in els for i in ids))
    nxt: dict[str, list[str]] = {}
    for f in flows:
        nxt.setdefault(f.get("sourceRef"), []).append(f.get("targetRef"))
    for b in els.values():
        if b.tag == q("boundaryEvent"):
            nxt.setdefault(b.get("attachedToRef"), []).append(b.get("id"))

    def reach(srcs, edges):
        seen, todo = set(srcs), list(srcs)
        while todo:
            for m in edges.get(todo.pop(), []):
                if m not in seen:
                    seen.add(m)
                    todo.append(m)
        return seen

    fwd = reach([s.get("id") for s in starts], nxt)
    add("every element is reachable from the start", set(els) <= fwd,
        ", ".join(sorted(set(els) - fwd)))
    rev: dict[str, list[str]] = {}
    for a, bs in nxt.items():
        for b in bs:
            rev.setdefault(b, []).append(a)
    back = reach([e.get("id") for e in ends], rev)
    add("every element can reach an end event (no dead ends)", set(els) <= back,
        ", ".join(sorted(set(els) - back)))
    splits = [e for e in els.values() if e.tag == q("exclusiveGateway") and len(nxt.get(e.get("id"), [])) > 1]
    bad = []
    for g in splits:
        outs = [f for f in flows if f.get("sourceRef") == g.get("id")]
        conds = [f for f in outs if f.find(q("conditionExpression")) is not None]
        if not g.get("default") or len(conds) != len(outs) - 1:
            bad.append(g.get("id"))
    add("every decision has conditions on all branches but one default", not bad, ", ".join(bad))
    users = [e for e in els.values() if e.tag == q("userTask")]
    add("every human task has an assignee group",
        all(u.find(f".//{z('assignmentDefinition')}") is not None for u in users))
    svc = [e for e in els.values() if e.tag == q("serviceTask")]
    add("every automated task has a job type and retries",
        all((t := s.find(f".//{z('taskDefinition')}")) is not None and t.get("retries") for s in svc))
    return res


def _wrap(text: str, width: int = 17, lines: int = 3) -> list[str]:
    out, cur = [], ""
    for w in text.split():
        if cur and len(cur) + 1 + len(w) > width:
            out.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    out.append(cur)
    return out[:lines]


def to_svg(proc: dict, highlight: set[str] | None = None, uid: str = "") -> str:
    g = graph(proc)
    highlight = highlight or set()
    W, H = 60 + g["cols"] * CW + 40, 50 + max(g["rows"], 1) * RH + 40
    p = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
         f'font-family="system-ui,sans-serif" font-size="11"><defs><marker id="ah{uid}" viewBox="0 0 10 10" '
         'refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0L10 5L0 10z" '
         'fill="#556"/></marker></defs>']
    for e in g["edges"]:
        pts = route(g, e)
        d = " ".join(f"{'M' if i == 0 else 'L'}{x:.0f} {y:.0f}" for i, (x, y) in enumerate(pts))
        p.append(f'<path d="{d}" fill="none" stroke="#556" stroke-width="1.4" marker-end="url(#ah{uid})"/>')
        if e["label"]:
            x, y = pts[1] if len(pts) > 2 else pts[0]
            p.append(f'<text x="{x + 4:.0f}" y="{y - 5:.0f}" fill="#334" font-size="10">'
                     f'{escape(e["label"][:26])}</text>')
    fill = {"user": "#e8f1ff", "service": "#eef7ee", "agent": "#f3e8ff"}
    for nid, nd in g["nodes"].items():
        cx, cy, w, h = box(nd)
        t = nd["type"]
        cls = f' id="n-{nid}"'
        if t == "task":
            hl = ' stroke="#d9480f" stroke-width="3"' if nid in highlight else ' stroke="#345"'
            p.append(f'<rect{cls} x="{cx - w / 2:.0f}" y="{cy - h / 2:.0f}" width="{w}" height="{h}" rx="8" '
                     f'fill="{fill[nd["kind"]]}"{hl}/>')
            tag = {"user": "person", "service": "system", "agent": "AI"}[nd["kind"]]
            p.append(f'<text x="{cx - w / 2 + 5:.0f}" y="{cy - h / 2 + 12:.0f}" font-size="9" fill="#556">{tag}</text>')
            for i, ln in enumerate(_wrap(nd["name"])):
                p.append(f'<text x="{cx:.0f}" y="{cy - 6 + i * 13:.0f}" text-anchor="middle">{escape(ln)}</text>')
        elif t == "gateway":
            pts = f"{cx},{cy - 23} {cx + 23},{cy} {cx},{cy + 23} {cx - 23},{cy}"
            p.append(f'<polygon points="{pts}" fill="#fff8e1" stroke="#345"/>'
                     f'<text x="{cx}" y="{cy + 4}" text-anchor="middle" font-size="13">×</text>')
        elif t == "boundary":
            p.append(f'<circle cx="{cx}" cy="{cy}" r="9" fill="#fff" stroke="#d9480f" stroke-dasharray="3 2"/>'
                     f'<text x="{cx}" y="{cy + 3}" text-anchor="middle" font-size="8">t</text>')
        else:
            sw = 3 if t in ("end", "escalation") else 1.5
            p.append(f'<circle cx="{cx}" cy="{cy}" r="16" fill="#fff" stroke="#345" stroke-width="{sw}"/>')
            lab = nd["name"] if t in ("start", "end") else "Supervisor alerted"
            p.append(f'<text x="{cx}" y="{cy + 32}" text-anchor="middle" font-size="10">{escape(lab)}</text>')
    p.append("</svg>")
    return "".join(p)
