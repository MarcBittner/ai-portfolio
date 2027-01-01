"""Draws the made-up papers. Every person, firm, address and amount here is invented."""

import io
import random
from datetime import date, timedelta

import pypdfium2 as pdfium
from PIL import Image, ImageDraw, ImageFilter
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

from claimtrace.rules import day_text, money

W, H = letter


def draw_pdf(lines: list[str]) -> tuple[bytes, dict[int, tuple[float, float]]]:
    """One page. Returns the PDF and, per line number, its (top, bottom) as fractions of the page."""
    out = io.BytesIO()
    c = canvas.Canvas(out, pagesize=letter, invariant=1)
    y, spans = H - 72, {}
    for number, line in enumerate(lines):
        size, font = (16, "Helvetica-Bold") if number == 0 else (11.5, "Helvetica")
        c.setFont(font, size)
        c.drawString(64, y, line)
        spans[number] = ((H - y - size) / H, (H - y + 4) / H)
        y -= 28 if number == 0 else 19
    c.save()
    return out.getvalue(), spans


def _render(pdf: bytes, dpi: int) -> Image.Image:
    doc = pdfium.PdfDocument(pdf)
    image = doc[0].render(scale=dpi / 72, grayscale=True).to_pil().convert("L")
    doc.close()
    return image


def scan(lines: list[str], rng: random.Random, tilt: float = 0.8, smudge: tuple[int, str] | None = None,
         stain: tuple[int, str] | None = None, noise: int = 6, dpi: int = 200) -> bytes:
    """The page as a scanner would give it: a picture only, a bit tilted and grainy.

    smudge and stain name a line number and the text on it to be covered.
    """
    pdf, spans = draw_pdf(lines)
    page = _render(pdf, dpi)
    for mark, kind in ((smudge, "smudge"), (stain, "stain")):
        if not mark:
            continue
        number, text = mark
        from reportlab.pdfbase.pdfmetrics import stringWidth

        size, font = (16, "Helvetica-Bold") if number == 0 else (11.5, "Helvetica")
        before = lines[number][: lines[number].index(text)]
        left = (64 + stringWidth(before, font, size)) / W * page.width
        width = stringWidth(text, font, size) / W * page.width
        top, bottom = (f * page.height for f in spans[number])
        if kind == "smudge":
            box = (int(left), int(top), int(left + width), int(bottom))
            page.paste(page.crop(box).filter(ImageFilter.GaussianBlur(dpi / 90)), box[:2])
        else:
            page = _coffee(page, rng, left + width / 2, (top + bottom) / 2, width)
    page = page.rotate(rng.uniform(-tilt, tilt) if tilt else 0, resample=Image.BICUBIC, fillcolor="white")
    grain = Image.effect_noise(page.size, noise * 4).point(lambda v: v - 128 + 255 if v < 128 else 255)
    page = Image.composite(grain, page, grain.point(lambda v: 60 if v < 235 else 0))
    out = io.BytesIO()
    page.save(out, "PDF", resolution=dpi, quality=70)
    return out.getvalue()


def _coffee(page: Image.Image, rng: random.Random, x: float, y: float, width: float) -> Image.Image:
    """A dried cup mark over one line: a brown wash, a rim, and grounds across the writing.

    Strong enough that the OCR loses the words, thin enough that a person can still make them out.
    """
    base = page.convert("RGB")
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    rx, ry = width * 0.56, width * 0.09
    draw.ellipse((x - rx, y - ry, x + rx, y + ry), fill=(122, 74, 24, 120), outline=(92, 52, 14, 170), width=3)
    for _ in range(int(width * 1.1)):
        dx, dy = rng.gauss(0, width * 0.2), rng.gauss(0, 8)
        r = rng.uniform(1.0, 3.0)
        draw.ellipse((x + dx - r, y + dy - r, x + dx + r, y + dy + r), fill=(78, 42, 10, 215))
    layer = layer.filter(ImageFilter.GaussianBlur(0.8))
    return Image.alpha_composite(base.convert("RGBA"), layer).convert("RGB")


def typed(lines: list[str]) -> bytes:
    return draw_pdf(lines)[0]


# --- the words on the papers -------------------------------------------------

def move_out_letter(c: dict) -> list[str]:
    keys = day_text(c["keys_returned"])
    return [
        "Notice of move-out",
        f"From: {c['tenant']}",
        f"To: {c['landlord']}",
        f"Rental unit: {c['unit']}",
        "",
        f"My lease term ends on {day_text(c['keys_returned'] + timedelta(days=c.get('lease_gap', 12)))}.",
        "I have moved out and cleared the unit.",
        f"Keys returned: {keys}",
        "Please send my deposit to the forwarding address below.",
        f"Forwarding address: {c['forward']}",
        "",
        f"Signed, {c['tenant']}",
    ]


def receipt(c: dict) -> list[str]:
    return [
        "Receipt for security deposit",
        c["landlord"],
        f"Receipt date: {day_text(c['keys_returned'] - timedelta(days=c.get('tenancy', 380)))}",
        f"Received from: {c['tenant']}",
        f"Rental unit: {c['unit']}",
        "",
        f"Security deposit received: {money(c['deposit_paid'])}",
        f"Monthly rent: {money(c.get('rent', c['deposit_paid']))}",
        "Paid by bank transfer. Keep this receipt.",
    ]


def deduction_list(c: dict) -> list[str]:
    rows = [f"{name}: {money(value)}" for name, value in c["deductions"]]
    proof = "Copies of receipts are attached." if c["receipts_attached"] == "yes" else "No receipts are attached."
    return [
        "Itemized list of deductions",
        c["landlord"],
        f"Inspection done: {day_text(c['keys_returned'] + timedelta(days=2))}",
        f"Date this list was sent: {day_text(c['list_sent'])}",
        f"To: {c['tenant']}",
        "",
        *rows,
        f"Total for cleaning and repairs: {money(c['cleaning_repairs'])}",
        f"Amount returned with this list: {money(c['refunded'])}",
        proof,
    ]


def statement(c: dict) -> list[str]:
    sent = c["statement_sent"]
    rows = [(sent - timedelta(days=19), "HILLSIDE GROCERY", 4318), (c["bought"], c["merchant"], c["charge"]),
            (sent - timedelta(days=9), "CITY TRANSIT PASS", 2500), (c.get("bought2", c["bought"]),
            c.get("merchant2", c["merchant"]), c.get("charge2", c["charge"])),
            (sent - timedelta(days=3), "CORNER PHARMACY", 1275)]
    return [
        "Credit card statement",
        c["issuer"],
        f"Cardholder: {c['tenant']}",
        f"Statement sent: {day_text(sent)}",
        f"Payment due date: {day_text(sent + timedelta(days=25))}",
        "",
        "Date         Description                Amount",
        *[f"{d:%m/%d/%Y}   {name}   {money(v)[1:]}" for d, name, v in sorted(rows, key=lambda r: r[0])],
        "",
        f"Billing error notices: {c['issuer']}, P.O. Box 4410",
    ]


def dispute_letter(c: dict) -> list[str]:
    return [
        "Billing error notice",
        f"Date of this letter: {day_text(c['letter_date'])}",
        f"From: {c['tenant']}",
        f"To: {c['issuer']}, P.O. Box 4410",
        "",
        f"The statement sent {day_text(c['statement_sent'])} shows the same purchase twice:",
        f"{c['merchant']}, {money(c['charge'])}, on {c['bought']:%m/%d/%Y}.",
        "I made this purchase once. Please correct the error.",
        "",
        f"Signed, {c['tenant']}",
    ]


def delivery_record(c: dict) -> list[str]:
    return [
        "Certified mail delivery record",
        "Tracking number 7019 0000 5521 0418",
        f"Posted on: {day_text(c['letter_date'] + timedelta(days=1))}",
        f"Delivered and signed for on: {day_text(c['notice_received'])}",
        f"Delivered to: {c['issuer']}, P.O. Box 4410",
    ]


DOCS = {
    "deposit": [("move-out-letter", "Move-out letter", move_out_letter),
                ("deposit-receipt", "Deposit receipt", receipt),
                ("deduction-list", "List of deductions", deduction_list)],
    "card": [("statement", "Card statement", statement), ("dispute-letter", "Dispute letter", dispute_letter),
             ("delivery-record", "Delivery record", delivery_record)],
}

D = date

CASES = [
    {"id": "maple-court", "kind": "deposit", "title": "Maple Court: deposit came back short",
     "tenant": "Robin Sample", "landlord": "Example Rentals", "unit": "14 Maple Court, Unit 3",
     "forward": "220 Alder Street, Apt 5", "deposit_paid": 185000, "refunded": 40000,
     "keys_returned": D(2026, 9, 1), "list_sent": D(2026, 10, 5), "cleaning_repairs": 145000,
     "deductions": [("Painting, whole unit", 90000), ("Cleaning", 35000), ("Carpet", 20000)],
     "receipts_attached": "no", "scanned": ["deposit-receipt", "deduction-list"]},
    {"id": "card-double", "kind": "card", "title": "Card statement with two identical charges",
     "tenant": "Jordan Sample", "issuer": "Sample Bank Card Services", "merchant": "BRIGHTWAY FITNESS",
     "charge": 8640, "bought": D(2026, 5, 29), "statement_sent": D(2026, 6, 5), "letter_date": D(2026, 6, 19),
     "notice_received": D(2026, 6, 24), "scanned": ["delivery-record"]},
    {"id": "birch-lane", "kind": "deposit", "title": "Birch Lane: a cleaning charge after move-out",
     "tenant": "Casey Sample", "landlord": "Placeholder Property Care", "unit": "8 Birch Lane",
     "forward": "51 Cedar Road", "deposit_paid": 160000, "refunded": 149000,
     "keys_returned": D(2026, 7, 7), "list_sent": D(2026, 7, 24), "cleaning_repairs": 11000,
     "deductions": [("Cleaning", 11000)], "receipts_attached": "no", "scanned": ["move-out-letter"]},
    {"id": "card-late", "kind": "card", "title": "Card dispute sent in the spring",
     "tenant": "Avery Sample", "issuer": "Demo Credit Union Card", "merchant": "NORTHSIDE HARDWARE",
     "charge": 13250, "bought": D(2026, 2, 27), "statement_sent": D(2026, 3, 6), "letter_date": D(2026, 5, 14),
     "notice_received": D(2026, 5, 19), "scanned": ["statement"]},
    {"id": "coffee-stain", "kind": "deposit", "title": "Willow Way: a letter with a coffee stain",
     "tenant": "Morgan Sample", "landlord": "Example Rentals", "unit": "77 Willow Way",
     "forward": "9 Poplar Avenue", "deposit_paid": 210000, "refunded": 90000,
     "keys_returned": D(2026, 9, 8), "list_sent": D(2026, 10, 6), "cleaning_repairs": 120000,
     "deductions": [("Floor refinishing", 95000), ("Cleaning", 25000)], "receipts_attached": "no",
     "scanned": ["move-out-letter", "deposit-receipt"], "stain": "move-out-letter"},
    {"id": "aspen-row", "kind": "deposit", "title": "Aspen Row: a list on the last day",
     "tenant": "Riley Sample", "landlord": "Placeholder Property Care", "unit": "3 Aspen Row",
     "forward": "18 Elm Terrace", "deposit_paid": 140000, "refunded": 114000,
     "keys_returned": D(2026, 8, 3), "list_sent": D(2026, 8, 24), "cleaning_repairs": 26000,
     "deductions": [("Deep cleaning", 26000)], "receipts_attached": "no", "scanned": ["deduction-list"]},
]


def build_case(case: dict, seed: int) -> list[tuple[str, str, bytes]]:
    """(file name, paper title, PDF bytes) for each paper of a case."""
    rng = random.Random(seed)
    out = []
    for slug, title, words in DOCS[case["kind"]]:
        lines = words(case)
        marks = {}
        for kind in ("smudge", "stain"):
            if case.get(kind) == slug:
                number = next(i for i, text in enumerate(lines) if case.get(f"{kind}_line", "Keys returned") in text)
                marks[kind] = (number, lines[number].split(": ", 1)[1])
        if slug in case.get("scanned", []):
            data = scan(lines, rng, tilt=case.get("tilt", 0.8), noise=case.get("noise", 6), **marks)
        else:
            data = typed(lines)
        out.append((f"{slug}.pdf", title, data))
    return out
