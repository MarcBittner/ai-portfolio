"""PDF design report for one solution, and PDF record of a finished review."""

from fpdf import FPDF

from .checks import area
from .tasks import Task


def _clean(text: str) -> str:
    return text.encode("latin-1", "replace").decode("latin-1")


def _pdf(title: str) -> FPDF:
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 14)
    pdf.multi_cell(0, 8, _clean(title), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", size=10)
    return pdf


def _line(pdf: FPDF, text: str):
    pdf.multi_cell(0, 6, _clean(text), new_x="LMARGIN", new_y="NEXT")


def design_report(task: Task, side: str) -> bytes:
    sol = getattr(task, side)
    pdf = _pdf(f"Design report: {task.title}, solution {side.upper()}")
    _line(pdf, task.prompt)
    _line(pdf, "Rooms:")
    for room in sol.rooms:
        _line(pdf, f"  {room[0]}: {room[3]} x {room[4]} mm, {area(room):.1f} m2")
    _line(pdf, f"Total floor area: {sum(area(r) for r in sol.rooms):.1f} m2")
    _line(pdf, "Doors:")
    for d in sol.doors:
        _line(pdf, f"  {d.a} to {d.b}: {d.width} mm clear")
    _line(pdf, "Windows:")
    for w in sol.windows:
        _line(pdf, f"  {w.room}: {w.width} x {w.height} mm")
    return bytes(pdf.output())


def review_record(task: Task, review: dict, result: dict) -> bytes:
    pdf = _pdf(f"Review record: {task.title}")
    for side in ("a", "b"):
        r = review["ratings"][side]
        _line(pdf, f"Solution {side.upper()}: physical fit {r['fit']}/5, code soundness {r['code']}/5, "
                   f"completeness {r['completeness']}/5, usability: {r['usability']}")
    _line(pdf, f"First preference: {review['first_preference'].upper()}")
    _line(pdf, f"Final preference: {review['preferred'].upper()}")
    _line(pdf, f"Flaw summary: {review['summary']}")
    _line(pdf, f"Check triage, {result['agreed']} of {result['total']} match the answer key:")
    for row in result["rows"]:
        _line(pdf, f"  {row['side'].upper()} {row['message']} You: {row['yours'] or 'not marked'}; "
                   f"key: {row['key']}")
    return bytes(pdf.output())
