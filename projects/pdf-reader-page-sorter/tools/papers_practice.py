"""Ten papers, 30 pages, used to work out the sorting rules. Other layouts than the 60 that are counted."""

from engine import cols, hand, logo, page, para, scan, stamp, table, title

T = "Times"


def p(*blocks, **kw):
    kw.setdefault("font", T)
    kw.setdefault("margin", 24)
    return page(*blocks, **kw)


PROSE = [
    "The supplier keeps the equipment in working order and writes down each visit. A visit starts when the "
    "technician signs in at the desk and ends when the ward lead signs the sheet.",
    "Faults are reported by telephone. The desk repeats the fault back so that both sides mean the same thing. "
    "A fault that puts a patient at risk is handled before anything else that day.",
    "Neither side may publish the prices of this paper. The duty lasts for five years after the paper ends.",
]


def long(prefix, start, n):
    return [[f"{prefix} {i}", str(30 + 7 * i), f"{i % 4 + 1} days", str(500 + 11 * i)] for i in range(start, start + n)]


HEAD = ["Item", "Price", "Delivery", "Code"]
W = [60, 30, 30, 30]
GRID = [["Pump", "12", "300"], ["Monitor", "9", "210"], ["Bed", "30", "90"], ["Lamp", "4", "60"]]
GAPS = [["Pump", "12", "", "9"], ["Monitor", "", "210", ""], ["Bed", "30", "90", ""], ["Lamp", "", "60", "5"]]

DOCS = {
    "practice-01": [
        p(title("Framework paper"), para(*PROSE)),
        p(title("Terms in two columns"), cols(PROSE, PROSE[::-1])),
        p(title("Fee table"), table(["Device", "Count", "Fee"], GRID, [70, 35, 35], "grid")),
    ],
    "practice-02": [
        p(title("Fee table with gaps"), table(["Device", "Day", "Night", "Loan"], GAPS, [60, 30, 30, 30], "grid"),
          right="ai"),
        p(title("Rates without lines"), table(["Device", "Day", "Night", "Loan"], GAPS, [60, 32, 32, 32], "none"),
          right="ai"),
        p(title("Short rates without lines"), table(["Role", "Early", "Late"], GRID, [60, 40, 40], "none")),
    ],
    "practice-03": [
        p(title("Long list"), table(HEAD, long("Clip", 1, 26), W, "rules"), right="ai"),
        p(table(HEAD, long("Clip", 27, 9), W, "rules", head=False), right="ai"),
        p(title("Notes to the list"), para(*PROSE[:2]), stamp("ON FILE")),
    ],
    "practice-04": [
        p(title("Two lists"), table(["Lead", "Cost", "Pad", "Box"],
          [["Chest lead", "31", "Gel pad", "8"], ["Limb lead", "27", "Foam pad", "9"], ["Long lead", "44", "", ""],
           ["Short lead", "19", "", ""], ["Spare lead", "22", "", ""]], [45, 30, 45, 30], "none"), right="ai"),
        p(title("Cover letter"), logo(), para(*PROSE[1:])),
        p(title("Newsletter"), cols(PROSE[:2], PROSE[1:])),
    ],
    "practice-05": [
        p(title("Scanned sheet"), para(*PROSE[:2]), right="ai", scan=scan(1.0, 10)),
        p(title("Scanned fees"), table(["Device", "Count", "Fee"], GRID, [70, 35, 35]), right="ai",
          scan=scan(-0.8, 12, layer="poor")),
        p(title("Faxed fees"), table(["Device", "Count", "Fee"], GRID, [70, 35, 35]), right="person",
          scan=scan(0.9, 22, faint=0.8, blur=1.1)),
    ],
    "practice-06": [
        p(title("Memo from the desk"), para(*PROSE), broken=True, right="ai"),
        p(title("Second memo"), para(*PROSE[:2]), broken=True, right="ai"),
        p(title("Plain memo"), para(*PROSE[:2])),
    ],
    "practice-07": [
        p(title("Charges"), para("One charge was changed by hand."),
          table(["Item", "Count", "Charge"], [["Hose", "2", "44"], ["Valve", "1", "130"]], [80, 35, 40]),
          hand("115", 1, 2), right="ai"),
        p(title("Charges"), table(["Item", "Count", "Charge"], [["Fuse", "4", "12"], ["Knob", "1", "6"]],
          [80, 35, 40], "none"), hand("15", 0, 2), right="ai"),
        p(title("Closing note"), para(PROSE[2]), stamp("PAID"), logo()),
    ],
    "practice-08": [
        p(title("Signed change"), para(PROSE[0]), table(["Device", "Old", "New"], GRID, [70, 35, 35]), right="ai",
          scan=scan(-1.2, 9)),
        p(title("Signatures"), para("Signed for both sides: ______________"), right="ai", scan=scan(0.3, 14)),
        p(title("Index of papers"), para(*PROSE[:1])),
    ],
    "practice-09": [
        p(title("Year plan"), table(["Month", "Ward", "Hours"],
          [["January", "3", "6"], ["April", "5", "4"], ["July", "2", "8"]], [60, 40, 40], "rules")),
        p(title("Year plan, notes"), para(*PROSE)),
        p(title("Contacts"), para("The desk answers from seven to seven.", PROSE[1])),
    ],
    "practice-10": [
        p(title("Loan list"), table(["Unit", "Week", "Month"],
          [["Scanner", "400", "1,300"], ["Table", "90", ""], ["Cart", "", "150"]], [70, 40, 40], "grid", shade=True),
          right="ai"),
        p(title("Loan terms"), para(*PROSE[:2])),
        p(title("Loan terms, continued"), cols(PROSE[::-1], PROSE)),
    ],
}
