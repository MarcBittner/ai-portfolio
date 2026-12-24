"""The test report: procedures, results and the change procedure, as a PDF to sign."""
import hashlib

from fpdf import FPDF
from fpdf.enums import XPos, YPos

from . import plan, rules
from .parse import VENDORS
from .tunnels import BOXES, Lab

WORD = {"pass": "PASS", "fail": "FAIL", "check": "CHECK BY HAND"}
COLOR = {"pass": (20, 110, 60), "fail": (176, 32, 32), "check": (140, 90, 0)}
NEXT = {"new_x": XPos.LMARGIN, "new_y": YPos.NEXT}


class _Pdf(FPDF):
    title_line = ""

    def footer(self) -> None:
        self.set_y(-12)
        self.set_font("Helvetica", size=8)
        self.set_text_color(90)
        self.cell(0, 5, f"{self.title_line}   Page {self.page_no()} of {{nb}}")


def _t(text: str) -> str:
    return text.encode("latin-1", "replace").decode("latin-1")


def _head(pdf: _Pdf, text: str, size: int = 13) -> None:
    if pdf.will_page_break(30):
        pdf.add_page()
    pdf.ln(3)
    pdf.set_font("Helvetica", "B", size)
    pdf.set_text_color(0)
    pdf.multi_cell(0, size * 0.5, _t(text), **NEXT)
    pdf.ln(1)


def _row(pdf: _Pdf, label: str, text: str, mono: bool = False) -> None:
    lines = max(1, len(text) // 90 + text.count("\n") + 1)
    if pdf.will_page_break(min(lines * 4.6, 60)):
        pdf.add_page()
    pdf.set_text_color(0)
    pdf.set_font("Helvetica", "B", 9)
    y, page = pdf.get_y(), pdf.page_no()
    pdf.cell(32, 4.6, _t(label))
    pdf.set_font("Courier" if mono else "Helvetica", size=8.5 if mono else 9)
    pdf.set_xy(pdf.l_margin + 32, y)
    pdf.multi_cell(0, 4.6, _t(text), align="L", **NEXT)
    if pdf.page_no() == page:
        pdf.set_y(max(pdf.get_y(), y + 4.6))


def build(s: dict, order: list[str]) -> bytes:
    memo: dict = {}
    lab = Lab(s, memo)
    found = rules.check(lab)
    walk = plan.walk(s, order, memo) if order else None
    pdf = _Pdf(format="Letter")
    pdf.title_line = f"Two-tunnel solution {lab.sites[0]} - {lab.sites[1]}, checked for {s['as_of']}".encode(
        "latin-1", "replace").decode("latin-1")
    pdf.set_margins(18, 16)
    pdf.set_auto_page_break(True, 16)
    pdf.add_page()
    _head(pdf, "Test report and change procedure", 17)
    fails = sum(r["status"] == "fail" for r in found)
    checks = sum(r["status"] == "check" for r in found)
    _row(pdf, "Solution", pdf.title_line)
    _row(pdf, "Result", f"{fails} of {len(found)} tests failed, {checks} to check by hand")
    for name, link in lab.links.items():
        state = "up" if lab.running()[name] else "down"
        _row(pdf, f"{name.capitalize()} tunnel", f"{state}; IKE: {', '.join(link.ike) or 'no common suite'}")
    for site in "AB":
        back = all(lab.cold(site)[0].values())
        _row(pdf, "Power cut", f"{lab.sites[site == 'B']}: " + ("both tunnels come back" if back else "tunnels stay down"))
    _row(pdf, "How to read it", "Results are worked out from the configuration and certificate text listed below, not "
         "measured on the gateways. Run each procedure on the devices, write down what you see, and sign.")

    _head(pdf, "1. Configurations tested")
    for box in BOXES:
        d = lab.boxes[box]
        digest = hashlib.sha256(s["boxes"][box]["config"].encode()).hexdigest()
        _row(pdf, d.hostname, f"{lab.where(box)}, {VENDORS[d.vendor]}\nSHA-256 {digest}", mono=True)

    _head(pdf, "2. Test procedures and results")
    for n, r in enumerate(found, 1):
        _head(pdf, f"Test {n}. {r['title']}", 11)
        pdf.set_text_color(*COLOR[r["status"]])
        pdf.set_font("Helvetica", "B", 10)
        pdf.cell(0, 5, WORD[r["status"]], **NEXT)
        _row(pdf, "Reference", r["ref"])
        _row(pdf, "Procedure", r["how"].replace("; ", "\n"), mono=True)
        _row(pdf, "Expected", r["expect"])
        seen = [(f"{lab.name(f['box'])} line {f['line']}: " if f["box"] else "") + f["text"] for f in r["findings"]]
        _row(pdf, "From config", "\n".join(seen) or "As expected")
        _row(pdf, "On device", "______________________________   Tester ____________   Date __________")

    if walk:
        _head(pdf, "3. Change procedure")
        _row(pdf, "Before you start", "Save every running configuration. On the far site use a timed revert "
             "(IOS XE: configure terminal revert timer 10, then configure confirm; Junos: commit confirmed 10, then "
             "commit). IOS XE needs the archive feature for this.")
        for n, x in enumerate(walk["steps"], 1):
            where = ", ".join(c["host"] for c in x["changes"])
            _head(pdf, f"Step {n}. {where}: {x['title']}", 11)
            _row(pdf, "Why here", x["why"])
            for c in x["changes"]:
                extra = "(load the new certificate file first)\n" if c["loads_certificate"] else ""
                _row(pdf, "Commands", f"{extra}{c['commands']}", mono=True)
                _row(pdf, "Then check", c["check"], mono=True)
                _row(pdf, "Rollback", c["rollback"], mono=True)
            _row(pdf, "Tunnels after", ", ".join(f"{t} {'up' if up else 'DOWN'}" for t, up in x["tunnels"].items()))
            if x["outcome"] != "ok":
                _row(pdf, "STOP", "This step drops a tunnel. " + "; ".join(x["faults"]))
            _row(pdf, "Done", "Engineer ____________   Time __________")
        if walk["not_reached"]:
            _row(pdf, "Not reached", f"{len(walk['not_reached'])} steps come after the drop")
    return bytes(pdf.output())
