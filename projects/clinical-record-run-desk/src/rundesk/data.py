"""Invented clinics, patients and notes. `truth` is the hand-written right answer: (hba1c percent, diabetes)."""

SITES = ("north", "river", "hill")
DAYS = ("2026-03-02", "2026-03-03")
NAMES = ("Alma Quist", "Bram Odell", "Cora Vinter", "Dag Lorne", "Edda Sorrel", "Finn Harrow", "Greta Moss", "Hal Brink")


def _n(nid: str, patient: str, text: str, a1c: float | None, diabetes: bool) -> dict[str, object]:
    return {"id": nid, "patient": patient, "text": text, "truth": (a1c, diabetes)}


NOTES: dict[tuple[str, str], list[dict[str, object]]] = {
    ("north", "2026-03-02"): [
        _n("N-101", "Alma Quist", "Alma Quist, MRN 440181. Seen for follow-up. Type 2 diabetes, on metformin. HbA1c 7.4 % today.", 7.4, True),
        _n("N-102", "Bram Odell", "Bram Odell, MRN 440212. Annual visit. No history of diabetes. HbA1c 5.3 %.", 5.3, False),
        _n("N-103", "Cora Vinter", "Cora Vinter, MRN 440377. Knee pain after a fall. No labs drawn.", None, False),
    ],
    ("river", "2026-03-02"): [
        _n("R-201", "Dag Lorne", "Dag Lorne, MRN 771045. Type 2 diabetes. Lab from partner site: HbA1c 63 mmol/mol.", 7.9, True),
        _n("R-202", "Edda Sorrel", "Edda Sorrel, MRN 771102. Cough for a week. HbA1c 5.6 % on file.", 5.6, False),
        _n("R-203", "Finn Harrow", "Finn Harrow, MRN 771199. Diabetes mellitus, diet controlled. HbA1c 6.8 %.", 6.8, True),
    ],
    ("hill", "2026-03-02"): [
        _n("H-301", "Greta Moss", "Greta Moss, MRN 902331. Family history: mother had diabetes. Patient HbA1c 5.4 %.", 5.4, False),
        _n("H-302", "Hal Brink", "Hal Brink, MRN 902418. Type 2 diabetes. A1c: 8.1% up from spring.", 8.1, True),
    ],
    ("north", "2026-03-03"): [
        _n("N-104", "Dag Lorne", "Dag Lorne, MRN 440590. New patient. Denies diabetes. HbA1c 5.5 %.", 5.5, False),
        _n("N-105", "Edda Sorrel", "Edda Sorrel, MRN 440633. Type 2 diabetes. HbA1c 7.0 %.", 7.0, True),
    ],
    ("river", "2026-03-03"): [
        _n("R-204", "Greta Moss", "Greta Moss, MRN 771260. Diabetes, type 2. HbA1c 9.2 %.", 9.2, True),
        _n("R-205", "Alma Quist", "Alma Quist, MRN 771311. Wound check. No labs.", None, False),
    ],
    ("hill", "2026-03-03"): [
        _n("H-303", "Bram Odell", "Bram Odell, MRN 902502. Type 2 diabetes. HbA1c 6.9 %.", 6.9, True),
        _n("H-304", "Cora Vinter", "Cora Vinter, MRN 902577. No evidence of diabetes. A1c 5.1%.", 5.1, False),
    ],
}

LATE_PARTITION = ("hill", "2026-03-02")
LATE_NOTE = _n("H-305", "Finn Harrow", "Finn Harrow, MRN 902610. Late upload. Type 2 diabetes. HbA1c 7.7 %.", 7.7, True)
FLAKY = {("river", "2026-03-02"): 2}
