"""Invented patients, orders and results, with what the old interface engine sent for each."""

HOSPITAL = "Northfield General"


def _msg(*segments: str) -> str:
    return "\r".join(segments)


def _msh(app: str, dest: str, kind: str, ctl: str) -> str:
    return f"MSH|^~\\&|{app}|NORTHFIELD|{dest}|NORTHFIELD|202601150830||{kind}|{ctl}|P|2.5.1"


def _adt(ctl, event, ids, name, location, mrn, ward_name):
    def build(app, pid3, ward):
        return _msg(
            _msh(app, "BEDBOARD", f"ADT^{event}", ctl),
            f"EVN|{event}|202601150830",
            f"PID|1||{pid3}||{name}||19610412|F",
            f"PV1|1|I|{ward}^{location}",
        )

    return {
        "id": ctl,
        "source": build("REGISTRATION", ids, ward_name[0]),
        "old": build("OLDENGINE", mrn, ward_name[1]),
    }


def _ids(ent, mrn):
    return f"{ent}^^^EMPI^PI~{mrn}^^^NORTHFIELD^MR", f"{mrn}^^^NORTHFIELD^MR"


def _oru(ctl, patient, mrn, order, results):
    def build(app):
        return _msg(
            _msh(app, "CHART", "ORU^R01", ctl),
            f"PID|1||{mrn}^^^NORTHFIELD^MR||{patient}",
            f"OBR|1|{ctl}-O|{ctl}-F|{order}",
            *results,
        )

    return {"id": ctl, "source": build("LABSYSTEM"), "old": build("OLDENGINE")}


def _orm(ctl, patient, mrn, exam, code, word, ordering, on_obr):
    def build(app, obr16, priority):
        fields = [""] * 27
        fields[0], fields[1], fields[3] = "1", f"{ctl}-O", exam
        fields[15] = obr16
        fields[26] = f"^^^^^{priority}" if priority else ""
        return _msg(
            _msh(app, "RADIOLOGY", "ORM^O01", ctl),
            f"PID|1||{mrn}^^^NORTHFIELD^MR||{patient}",
            f"ORC|NW|{ctl}-O|||||^^^^^{code}|||||{ordering}",
            ("OBR|" + "|".join(fields)).rstrip("|"),
        )

    return {
        "id": ctl,
        "source": build("ORDERENTRY", ordering if on_obr else "", ""),
        "old": build("OLDENGINE", ordering, word),
    }


FEEDS = [
    {
        "id": "adt",
        "name": "Admits and transfers",
        "route": "Registration to bed board",
        "transform": "Cutover.AdtToBedBoard",
        "messages": [
            _adt("ADT0001", "A01", _ids("E90001", "004417")[0], "OKAFOR^ADA", "412^A", _ids("E90001", "004417")[1],
                 ("4W", "4 WEST")),
            _adt("ADT0002", "A02", _ids("E90002", "006032")[0], "LINDQVIST^PER", "07^B",
                 _ids("E90002", "006032")[1], ("ICU2", "ICU")),
            _adt("ADT0003", "A08", "007781^^^NORTHFIELD^MR", "MARSH^DELIA", "210^A", "007781^^^NORTHFIELD^MR",
                 ("MED2", "MED2")),
            _adt("ADT0004", "A01", _ids("E90004", "008190")[0], "RAO^KIRAN", "03^A", _ids("E90004", "008190")[1],
                 ("ED1", "EMERGENCY")),
        ],
    },
    {
        "id": "oru",
        "name": "Lab results",
        "route": "Lab system to chart",
        "transform": "Cutover.LabResultToChart",
        "messages": [
            _oru("ORU0001", "OKAFOR^ADA", "004417", "BMP^Basic metabolic panel", [
                "OBX|1|NM|K^Potassium||6.8|mmol/L|3.5-5.1|HH|||F",
                "NTE|1||Critical value phoned to the floor at 08:21",
                "OBX|2|NM|NA^Sodium||139|mmol/L|136-145||||F",
            ]),
            _oru("ORU0002", "LINDQVIST^PER", "006032", "CBC^Complete blood count", [
                "OBX|1|NM|HGB^Hemoglobin||6.9|g/dL|13.5-17.5|LL|||F",
            ]),
            _oru("ORU0003", "MARSH^DELIA", "007781", "COAG^Coagulation panel", [
                "OBX|1|NM|INR^INR||1.1||0.8-1.2||||F",
                "NTE|1||Specimen slightly hemolyzed, redraw if unexpected",
            ]),
            _oru("ORU0004", "RAO^KIRAN", "008190", "TSH^Thyroid stimulating hormone", [
                "OBX|1|NM|TSH^TSH||2.1|mIU/L|0.4-4.0||||F",
            ]),
        ],
    },
    {
        "id": "orm",
        "name": "Imaging orders",
        "route": "Order entry to radiology",
        "transform": "Cutover.OrderToRadiology",
        "messages": [
            _orm("ORM0001", "OKAFOR^ADA", "004417", "CTHEAD^CT head without contrast", "S", "STAT",
                 "1234^FERRIS^JO", False),
            _orm("ORM0002", "LINDQVIST^PER", "006032", "CXR^Chest X-ray portable", "A", "ASAP",
                 "2210^OYELARAN^TEMI", True),
            _orm("ORM0003", "MARSH^DELIA", "007781", "USABD^Ultrasound abdomen", "R", "ROUTINE",
                 "3307^BAPTISTE^LUC", False),
            _orm("ORM0004", "RAO^KIRAN", "008190", "CTA^CT angiogram chest", "S", "STAT", "1234^FERRIS^JO", True),
        ],
    },
]

FIXES = {
    "mrn": {"feed": "adt", "field": "PID-3", "title": "Send the medical record number",
            "impact": "The bed board files the patient under the enterprise number, so a known patient "
                      "looks new and can get a second record."},
    "ward": {"feed": "adt", "field": "PV1-3", "title": "Translate ward codes",
             "impact": "The bed board does not know the raw ward code, so the bed stays shown as free."},
    "flags": {"feed": "oru", "field": "OBX-8", "title": "Carry the abnormal flag",
              "impact": "A critical potassium of 6.8 shows in the chart like a normal result."},
    "notes": {"feed": "oru", "field": "NTE", "title": "Keep the lab's notes",
              "impact": "The note that a sample was hemolyzed, or that the floor was phoned, never reaches the chart."},
    "priority": {"feed": "orm", "field": "OBR-27", "title": "Translate priority codes",
                 "impact": "Radiology only recognises STAT, so a STAT head CT queues as routine."},
    "provider": {"feed": "orm", "field": "OBR-16", "title": "Fill the ordering provider",
                 "impact": "The radiologist has nobody to call about an urgent finding."},
}

INTENDED = {
    "MSH-3": {"impact": "The sending application name changes. Check that no receiver filters on the old name.",
              "reason": "Sender is now HealthConnect. Receiving systems confirmed they do not filter on it."},
}
