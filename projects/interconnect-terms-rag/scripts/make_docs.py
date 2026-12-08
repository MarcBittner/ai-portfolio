"""Writes the fictional PDF set. Needs reportlab and pillow (not runtime dependencies)."""

import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.pagesizes import letter
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

OUT = Path(__file__).resolve().parent.parent / "src" / "ictrag" / "data"
W, H = letter

DOCS = {
    "ground-lease": [
        ["SOLAR GROUND LEASE", "Status: EXECUTED. Effective Date: March 14, 2022.", "Project: Cinder Flat Solar, 150 MWac.",
         "This Solar Ground Lease is made between Dorothy Quill (Lessor), telephone (575) 555-0142, and Cinder Flat Solar LLC (Lessee) for approximately 1,180 acres in Section 14.",
         "1. Term. The operating term of this Lease is 25 years from the Commercial Operation Date, with two renewal options of five years each."],
        ["2. Rent. Lessee shall pay rent of $900 per acre per year during the operating term.",
         "3. Escalation. Rent shall increase by 2.0% per year on each anniversary of the Commercial Operation Date.",
         "Rent is paid by wire to Lessor account no. 4417829930."],
        ["4. Termination by Lessee. Lessee may terminate this Lease before the Commercial Operation Date on 90 days written notice to Lessor.",
         "5. Assignment. Lessee may collaterally assign this Lease to a lender without the consent of Lessor."],
        ["6. Decommissioning. Within 12 months after expiration, Lessee shall remove all improvements and restore the surface to a depth of three feet."],
    ],
    "lease-amendment-1": [
        ["FIRST AMENDMENT TO SOLAR GROUND LEASE", "Status: EXECUTED. Effective Date: June 1, 2023.",
         "This First Amendment amends the Solar Ground Lease dated March 14, 2022.",
         "1. Section 3 is deleted and replaced: Rent shall increase by 2.5% per year on each anniversary of the Commercial Operation Date.",
         "2. All other terms of the Lease remain in full force."],
    ],
    "lease-amendment-2": [
        ["SECOND AMENDMENT TO SOLAR GROUND LEASE", "Status: EXECUTED. Effective Date: September 20, 2024.",
         "This Second Amendment amends the Solar Ground Lease dated March 14, 2022, as amended by the First Amendment.",
         "1. Section 2 is deleted and replaced: Lessee shall pay rent of $1,050 per acre per year during the operating term."],
        ["2. Notices. Notices to Lessee shall be sent to land@cinderflat.example.",
         "3. Surveys. Lessee shall deliver an updated ALTA survey within 60 days of this amendment."],
        ["4. Miscellaneous. The parties ratify the Lease as amended.",
         "5. Longstop. Lessor may terminate this Lease if the Commercial Operation Date has not occurred by December 31, 2027."],
    ],
    "lease-amendment-3-draft": [
        ["THIRD AMENDMENT TO SOLAR GROUND LEASE", "Status: DRAFT, NOT SIGNED. Proposed date: February 3, 2025.",
         "This draft would amend the Solar Ground Lease dated March 14, 2022.",
         "1. Rent shall increase by 3.5% per year on each anniversary of the Commercial Operation Date.",
         "2. Lessor may terminate this Lease if the Commercial Operation Date has not occurred by June 30, 2027."],
    ],
    "interconnection-agreement": [
        ["LARGE GENERATOR INTERCONNECTION AGREEMENT", "Status: EXECUTED. Effective Date: January 10, 2023.",
         "Between the Transmission Provider and Cinder Flat Solar LLC for a 150 MW solar generating facility at the Mesa 230 kV substation.",
         "Article 1. This agreement governs interconnection service and network upgrades."],
        ["Appendix B. Milestones.", "Milestone 4. The In-Service Date is June 1, 2027.",
         "Milestone 6. The interconnection Commercial Operation Date is September 1, 2027."],
        ["Appendix C. Security.", "Interconnection Customer shall post network upgrade security of $4,200,000 before construction of network upgrades.",
         "Article 19. Assignment. Neither party may assign this agreement without the written consent of the other party, except to a lender."],
    ],
    "ppa": [
        ["POWER PURCHASE AGREEMENT", "Status: EXECUTED. Effective Date: August 22, 2023.",
         "Between a load serving entity (Buyer) and Cinder Flat Solar LLC (Seller) for 150 MW.",
         "1. Delivery Term. The delivery term of this agreement is 15 years from the Commercial Operation Date.",
         "2. Price. Buyer shall pay a contract price of $48.50 per MWh."],
        ["3. Guaranteed Date. Seller shall achieve the Guaranteed Commercial Operation Date of November 30, 2027.",
         "4. Delay Damages. Seller shall pay delay damages of $250 per MW per day for each day after the Guaranteed Commercial Operation Date."],
        ["5. Outside Date. Buyer may terminate this agreement if Commercial Operation has not occurred by May 31, 2028.",
         "6. Assignment. Seller shall not assign without Buyer consent, not to be unreasonably withheld."],
    ],
    "use-permit": [
        ["CONDITIONAL USE PERMIT CUP-2023-018", "Status: EXECUTED. Effective Date: April 4, 2023.",
         "The County approves a solar facility on the leased lands.",
         "Condition 7. This permit expires on March 31, 2027 unless construction has commenced.",
         "Condition 11. The permittee shall post decommissioning security of $1,800,000 before a building permit is issued."],
    ],
    "title-commitment": [
        ["COMMITMENT FOR TITLE INSURANCE", "Status: EXECUTED. Effective Date: May 15, 2024.",
         "Schedule B exceptions.", "Exception 9. A reservation of one half of all oil, gas and minerals in a deed recorded in 1958, with right of surface entry.",
         "Exception 12. A deed of trust in favor of an agricultural lender, not yet subordinated to the Lease."],
    ],
}
# A second copy of the lease, as deal rooms always have.
DOCS["ground-lease-copy"] = DOCS["ground-lease"]

SCANNED = ("interconnection-amendment-1", [
    "FIRST AMENDMENT TO INTERCONNECTION AGREEMENT", "Status: EXECUTED. Effective Date: November 5, 2025.",
    "This amendment amends the Large Generator Interconnection Agreement dated January 10, 2023, following a restudy.",
    "1. Milestone 4 is revised: The In-Service Date is October 15, 2027.",
    "2. Milestone 6 is revised: The interconnection Commercial Operation Date is December 15, 2027.",
    "3. Appendix C is revised: Interconnection Customer shall post network upgrade security of $5,100,000.",
])


def text_pdf(name, pages):
    c = canvas.Canvas(str(OUT / f"{name}.pdf"), pagesize=letter, invariant=1)
    for n, paras in enumerate(pages, 1):
        y = H - 80
        for para in paras:
            c.setFont("Times-Roman", 12)
            for line in textwrap.wrap(para, 85):
                c.drawString(72, y, line)
                y -= 16
            y -= 12
        c.setFont("Times-Roman", 9)
        c.drawString(W / 2, 40, f"{n}")
        c.showPage()
    c.save()


def scanned_pdf(name, paras):
    img = Image.new("L", (1275, 1650), 244)
    d = ImageDraw.Draw(img)
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf", 28)
    y = 130
    for para in paras:
        for line in textwrap.wrap(para, 64):
            d.text((120, y), line, fill=30, font=font)
            y += 42
        y += 34
    img = img.rotate(1.1, fillcolor=244, resample=Image.BICUBIC).rotate(90, expand=True)
    img.save(OUT / f"{name}.jpg", quality=70)
    c = canvas.Canvas(str(OUT / f"{name}.pdf"), pagesize=(H, W), invariant=1)
    c.drawImage(ImageReader(str(OUT / f"{name}.jpg")), 0, 0, H, W)
    c.save()


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for name, pages in DOCS.items():
        text_pdf(name, pages)
    scanned_pdf(*SCANNED)
