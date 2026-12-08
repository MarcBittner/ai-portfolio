"""Step model -> BPMN 2.0 XML (Camunda 8 / zeebe extensions), structural validation, simple SVG layout."""
from xml.sax.saxutils import escape, quoteattr

from bpmndesk.parse import Model, Step

NS = ('xmlns:bpmn="http://www.omg.org/spec/BPMN/20100524/MODEL" '
      'xmlns:zeebe="http://camunda.org/schema/zeebe/1.0" '
      'xmlns:bpmndi="http://www.omg.org/spec/BPMN/20100524/DI" '
      'xmlns:dc="http://www.omg.org/spec/DD/20100524/DC"')
TAG = {"service": "serviceTask", "agent": "serviceTask", "user": "userTask"}


class Graph:
    def __init__(self):
        self.nodes: dict[str, dict] = {}
        self.flows: list[tuple[str, str, str, str]] = []
        self.order: list[str] = []

    def node(self, id_, name, kind, **kw):
        self.nodes[id_] = {"id": id_, "name": name, "kind": kind, **kw}
        self.order.append(id_)

    def flow(self, a, b, cond="", label=""):
        self.flows.append((f"f{len(self.flows) + 1}", a, b, cond, label)[:5])


def build_graph(m: Model) -> Graph:
    g = Graph()
    g.node("start", m.trigger, "start")
    prev, pending = "start", ("", "")
    for it in m.items:
        if isinstance(it, Step):
            g.node(it.id, it.name, it.kind, job=it.job_type, system=it.system)
            g.flow(prev, it.id, *pending)
            prev, pending = it.id, ("", "")
        else:
            g.node(it.gateway_id, f"{it.var.replace('_', ' ')}?", "xor", default=it.merge_id if not it.no else "")
            g.flow(prev, it.gateway_id, *pending)
            for st in (it.yes, it.no):
                if st:
                    g.node(st.id, st.name, st.kind, job=st.job_type, system=st.system)
            g.node(it.merge_id, "", "merge")
            g.flow(it.gateway_id, it.yes.id, it.condition, "yes")
            g.flow(it.yes.id, it.merge_id)
            if it.no:
                g.flow(it.gateway_id, it.no.id, "", "otherwise")
                g.flow(it.no.id, it.merge_id)
            else:
                g.flow(it.gateway_id, it.merge_id, "", "otherwise")
            prev = it.merge_id
    g.node("end", "Done", "end")
    g.flow(prev, "end", *pending)
    return g


def validate(g: Graph) -> list[str]:
    errs, ids = [], set(g.nodes)
    out, inc = {i: [] for i in ids}, {i: [] for i in ids}
    for _, a, b, *_ in g.flows:
        if a not in ids or b not in ids:
            errs.append(f"flow {a}->{b} references a missing node")
            continue
        out[a].append(b)
        inc[b].append(a)
    if sum(n["kind"] == "start" for n in g.nodes.values()) != 1:
        errs.append("needs exactly one start event")
    if not any(n["kind"] == "end" for n in g.nodes.values()):
        errs.append("needs an end event")
    seen, stack = set(), ["start"]
    while stack:
        x = stack.pop()
        if x in seen or x not in ids:
            continue
        seen.add(x)
        stack.extend(out[x])
    for i in sorted(ids - seen):
        errs.append(f"{i} is unreachable")
    for i, n in g.nodes.items():
        if n["kind"] != "end" and not out[i]:
            errs.append(f"{i} has no outgoing flow (dead end)")
        if n["kind"] == "xor":
            conds = [f for f in g.flows if f[1] == i and f[3]]
            if not conds:
                errs.append(f"gateway {i} has no FEEL condition")
        if n["kind"] == "service" and not n.get("job"):
            errs.append(f"service task {i} has no job type")
    return errs


def to_xml(g: Graph, title: str) -> str:
    pos = layout(g)
    out = [f'<?xml version="1.0" encoding="UTF-8"?>\n<bpmn:definitions {NS} id="defs_{title}" targetNamespace="urn:desk">',
           f'  <bpmn:process id="proc_{title}" name={quoteattr(title)} isExecutable="true">']
    ins = {i: [] for i in g.nodes}
    outs = {i: [] for i in g.nodes}
    for fid, a, b, *_ in g.flows:
        outs[a].append(fid)
        ins[b].append(fid)
    for i in g.order:
        n = g.nodes[i]
        k, nm = n["kind"], quoteattr(n["name"])
        io = "".join(f"<bpmn:incoming>{x}</bpmn:incoming>" for x in ins[i]) + "".join(
            f"<bpmn:outgoing>{x}</bpmn:outgoing>" for x in outs[i])
        if k == "start":
            out.append(f'    <bpmn:startEvent id="{i}" name={nm}>{io}</bpmn:startEvent>')
        elif k == "end":
            out.append(f'    <bpmn:endEvent id="{i}" name={nm}>{io}</bpmn:endEvent>')
        elif k in ("xor", "merge"):
            d = f' default="{next(f[0] for f in g.flows if f[1] == i and not f[3])}"' if k == "xor" else ""
            out.append(f'    <bpmn:exclusiveGateway id="{i}" name={nm}{d}>{io}</bpmn:exclusiveGateway>')
        else:
            ext = ""
            if k in ("service", "agent"):
                ext = (f'<bpmn:extensionElements><zeebe:taskDefinition type={quoteattr(n["job"])} retries="3"/>'
                       "</bpmn:extensionElements>")
            out.append(f'    <bpmn:{TAG[k]} id="{i}" name={nm}>{ext}{io}</bpmn:{TAG[k]}>')
    for fid, a, b, cond, label in g.flows:
        c = (f'<bpmn:conditionExpression xsi:type="bpmn:tFormalExpression" '
             f'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">{escape(cond)}</bpmn:conditionExpression>') if cond else ""
        out.append(f'    <bpmn:sequenceFlow id="{fid}" sourceRef="{a}" targetRef="{b}" name={quoteattr(label)}>{c}</bpmn:sequenceFlow>')
    out.append(f'  </bpmn:process>\n  <bpmndi:BPMNDiagram id="d"><bpmndi:BPMNPlane id="p" bpmnElement="proc_{title}">')
    for i, (x, y, w, h) in pos.items():
        out.append(f'    <bpmndi:BPMNShape id="s_{i}" bpmnElement="{i}"><dc:Bounds x="{x}" y="{y}" width="{w}" height="{h}"/></bpmndi:BPMNShape>')
    out.append("  </bpmndi:BPMNPlane></bpmndi:BPMNDiagram>\n</bpmn:definitions>")
    return "\n".join(out)


def layout(g: Graph) -> dict[str, tuple[int, int, int, int]]:
    """Longest-path columns; rows per branch so the two arms of a gateway sit above/below the spine."""
    nxt: dict[str, list[str]] = {i: [] for i in g.nodes}
    for _, a, b, *_ in g.flows:
        if a in nxt and b in nxt:
            nxt[a].append(b)
    col = {"start": 0}
    for i in g.order:
        for j in nxt[i]:
            col[j] = max(col.get(j, 0), col.get(i, 0) + 1)
    row: dict[str, int] = {}
    for i in g.order:
        if g.nodes[i]["kind"] == "xor":
            kids = nxt[i]
            for r, k in enumerate(kids):
                row[k] = row.get(i, 0) + (0 if r == 0 else 1)
    pos = {}
    for i in g.order:
        n = g.nodes[i]
        w, h = {"start": (36, 36), "end": (36, 36), "xor": (50, 50), "merge": (50, 50)}.get(n["kind"], (120, 70))
        cx, cy = 90 + col.get(i, 0) * 170, 70 + row.get(i, 0) * 110
        pos[i] = (cx - w // 2, cy - h // 2, w, h)
    return pos


def to_svg(g: Graph) -> str:
    pos = layout(g)
    W = max(x + w for x, _, w, _ in pos.values()) + 40
    H = max(y + h for _, y, _, h in pos.values()) + 40
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" font-family="system-ui" font-size="11">',
         '<defs><marker id="a" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 z" fill="#555"/></marker></defs>']
    for _, a, b, _cond, label in g.flows:
        xa, ya, wa, ha = pos[a]
        xb, yb, wb, hb = pos[b]
        x1, y1, x2, y2 = xa + wa, ya + ha / 2, xb, yb + hb / 2
        if y1 == y2:
            d = f"M{x1},{y1} L{x2},{y2}"
        else:
            mx = x1 + 20 if y2 > y1 else x2 - 20
            d = f"M{x1},{y1} L{mx},{y1} L{mx},{y2} L{x2},{y2}"
        s.append(f'<path d="{d}" fill="none" stroke="#555" marker-end="url(#a)"/>')
        if label:
            lx, ly = (x1 + 6, y1 - 6) if y1 == y2 else (mx + 6, y2 - 6)
            s.append(f'<text x="{lx}" y="{ly}" fill="#1f5fbf">{escape(label)}</text>')
    for i, (x, y, w, h) in pos.items():
        n = g.nodes[i]
        k = n["kind"]
        if k in ("start", "end"):
            s.append(f'<circle data-id="{i}" cx="{x + w / 2}" cy="{y + h / 2}" r="18" fill="#fff" stroke="#222" stroke-width="{1 if k == "start" else 3}"/>')
            s.append(f'<text x="{x + w / 2}" y="{y + h + 14}" text-anchor="middle">{escape(n["name"][:28])}</text>')
        elif k in ("xor", "merge"):
            cx, cy = x + w / 2, y + h / 2
            s.append(f'<polygon data-id="{i}" points="{cx},{y} {x + w},{cy} {cx},{y + h} {x},{cy}" fill="#fff8e1" stroke="#222"/><text x="{cx}" y="{cy + 4}" text-anchor="middle" font-weight="bold">X</text>')
            if n["name"]:
                s.append(f'<text x="{cx}" y="{y - 4}" text-anchor="middle">{escape(n["name"])}</text>')
        else:
            fill = {"user": "#e8f1ff", "agent": "#f1e8ff"}.get(k, "#eef7ee")
            s.append(f'<rect data-id="{i}" x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{fill}" stroke="#222"/>')
            words, lines, cur = n["name"].split(), [], ""
            for wd in words:
                if len(cur) + len(wd) > 17:
                    lines.append(cur)
                    cur = wd
                else:
                    cur = (cur + " " + wd).strip()
            lines.append(cur)
            for li, ln in enumerate(lines[:4]):
                s.append(f'<text x="{x + w / 2}" y="{y + 20 + li * 13}" text-anchor="middle">{escape(ln)}</text>')
            s.append(f'<text x="{x + 4}" y="{y - 3}" fill="#777">{ {"user": "user task", "agent": "AI agent", "service": "connector"}[k]}</text>')
    s.append("</svg>")
    return "".join(s)


def _branches(g: Graph, i: str, name: str) -> str:
    out = [f"{'if ' + f[3] if f[3] else 'otherwise'} go to {g.nodes[f[2]].get('name') or 'the next step'}"
           for f in sorted(g.flows, key=lambda f: not f[3]) if f[1] == i]
    return f"{name} ({'; '.join(out)})"


def facts(g: Graph) -> dict:
    kinds = [n["kind"] for n in g.nodes.values()]
    return {
        "tasks": sum(k in ("service", "agent", "user") for k in kinds),
        "connectors": [n["name"] for n in g.nodes.values() if n["kind"] == "service"],
        "agents": [n["name"] for n in g.nodes.values() if n["kind"] == "agent"],
        "human_tasks": [n["name"] for n in g.nodes.values() if n["kind"] == "user"],
        "gateways": [_branches(g, i, n["name"]) for i, n in g.nodes.items() if n["kind"] == "xor"],
    }
