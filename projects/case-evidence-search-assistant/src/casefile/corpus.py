"""Synthetic case file: every name, number and address is invented."""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Doc:
    id: str
    title: str
    type: str
    date: str
    pages: tuple[str, ...]
    amended_by: str | None = None
    superseded_phrases: tuple[str, ...] = ()
    ocr: dict = field(default_factory=dict)


DOCS: tuple[Doc, ...] = (
    Doc(
        "RPT-1", "Incident report 24-0117", "incident report", "2024-03-14",
        (
            ("INCIDENT REPORT 24-0117. Reporting officer: Officer Dana Whitlock, badge 4471. "
             "Dispatched at 22:03 on 03/14/2024 to Harlow Hardware, 218 Mill Street, for an alarm "
             "and a possible break-in. The alarm company logged the first trigger at 21:40. "
             "Responding officers arrived at 22:11 and found the rear door forced. "
             "The night watchman, Elias Varga, was found unresponsive in the stockroom. "
             "Medics pronounced him deceased at 22:36. The cash drawer was open and empty. "
             "A pry bar was recovered from the alley behind the building. "
             "The owner is Marta Ibsen, phone 555-014-2297, email marta.ibsen@harlowhardware.example."),
            ("WITNESS CANVASS. Neighbor Tomas Reyes (DOB 04/09/1971) reported hearing a loud crash "
             "around 21:45 and seeing a grey van parked in the alley. He did not see the driver. "
             "Reyes can be reached at 555-013-7781 and lives at 41 Mill Street. "
             "A second neighbor, Priya Anand, saw nobody but heard a dog barking. "
             "Evidence collected: pry bar (item 1), cigarette butt (item 2), tire cast from the alley "
             "(item 3). Items 1 through 3 were logged by Officer Whitlock at 23:20."),
        ),
        amended_by="RPT-1S",
        superseded_phrases=("first trigger at 21:40",),
    ),
    Doc(
        "RPT-1S", "Supplemental report 24-0117-S1 (amends RPT-1)", "amendment", "2024-03-19",
        (
            ("SUPPLEMENTAL REPORT 24-0117-S1 amends Incident Report 24-0117. Correction: the alarm "
             "company's first trigger was 21:47, not 21:40. The earlier figure came from a clock "
             "offset on the monitoring panel. The forced entry therefore happened after 21:47. "
             "The pronouncement time of 22:36 is unchanged. Reporting officer: Officer Dana Whitlock."),
        ),
    ),
    Doc(
        "TRN-1", "Witness interview, T. Reyes", "transcript", "2024-03-15",
        (
            ("DETECTIVE: Tell me what you heard on the night of March 14.\n"
             "REYES: A loud crash, like a metal door, around quarter to ten.\n"
             "DETECTIVE: What did you see in the alley?\n"
             "REYES: A grey van with a ladder rack on top. The plate started with 7KL.\n"
             "DETECTIVE: Did you see anyone near the van?\n"
             "REYES: No. I saw nobody, only the van."),
            ("DETECTIVE: Do you recognise the van?\n"
             "REYES: I think it belongs to the plumbing supply place on Dock Road.\n"
             "DETECTIVE: Can we reach you at the number you gave the officers?\n"
             "REYES: Yes, call me on 555-013-7781 any time."),
        ),
    ),
    Doc(
        "CAD-1", "Dispatch log (CAD) 2024-03-14", "dispatch log", "2024-03-14",
        (
            ("21:49 CALL RECEIVED. Alarm company reports activation at Harlow Hardware.\n"
             "22:03 UNIT 12 DISPATCHED. Possible break-in in progress.\n"
             "22:11 UNIT 12 ARRIVED. Rear door forced, one person down.\n"
             "22:14 MEDIC 5 ARRIVED. Patient unresponsive.\n"
             "22:36 PRONOUNCED. Medic 5 pronounces the patient deceased at the scene.\n"
             "23:20 EVIDENCE LOGGED. Three items logged by Unit 12."),
        ),
    ),
    Doc(
        "LAB-1", "Forensic lab report 24-0117-L", "lab report", "2024-03-21",
        (
            ("LAB REPORT 24-0117-L. Item 1, pry bar: a latent print was lifted and compared against "
             "the local database. The print matched no one on file. "
             "Item 3, tire cast: the tread is consistent with a commercial van tire, size 225/75R16. "
             "Item 2, cigarette butt: a DNA profile was obtained and submitted to the state database; "
             "results are pending."),
        ),
    ),
    Doc(
        "SCN-1", "Patrol field note (scanned)", "scanned note", "2024-03-16",
        (
            ("Spoke with the clerk at Dock Road Plumbing Supply. The grey van, plate 7KLM392, is "
             "registered to the shop. Driver of record on the 14th: Jon Stroud. "
             "Clerk says Stroud clocked out at 17:30. Stroud SSN on the employee form is 512-44-9087."),
        ),
        ocr={
            "rotation_corrected": 90,
            "mean_confidence": 0.81,
            "low_confidence": ["7KLM392", "17:30"],
            "note": "Fixture: text was pre-recognised; no image processing runs in this demo.",
        },
    ),
    Doc(
        "BWC-1", "Body-camera transcript, Unit 12", "transcript", "2024-03-14",
        (
            ("OFFICER WHITLOCK: Arriving at the rear of the building. The back door has pry marks "
             "at lock height.\n"
             "OFFICER WHITLOCK: One male down in the stockroom, not breathing. Calling it in.\n"
             "OFFICER WHITLOCK: The cash drawer is open. There is a boot print on the floor by it."),
        ),
    ),
    Doc(
        "REC-1", "Phone records summary", "records", "2024-03-25",
        (
            ("SUBSCRIBER RECORD. The number ending 4417 is registered to Jon Stroud, email "
             "jon.stroud@example.test. Tower data places the handset within 0.4 mile of Mill Street "
             "at 21:31 and again at 21:58 on 03/14/2024. No tower data is available after 22:10."),
        ),
    ),
)

DOC_BY_ID = {d.id: d for d in DOCS}
