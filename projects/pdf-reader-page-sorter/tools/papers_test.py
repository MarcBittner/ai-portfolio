"""The 20 papers and 60 pages that give the numbers. All of it is made up.

Written before any sorting rule: per page the reader a careful person would pick (`right`)
and the facts as (row name, column name, value with unit).
"""

from engine import cols, hand, logo, page, para, scan, stamp, table, title

GRID = "grid"


def _contract(
    no, site, p1, p1_facts, left, right, col_facts, cap, header, rows, widths, t_facts, closing, c_fact, blanks, mark
):
    return [
        page(
            title(f"Service agreement {no}: {site}"),
            para(
                "This agreement covers planned maintenance and repair of the equipment listed in the annex. "
                "The service company is called the provider and the hospital is called the customer.",
                *p1,
            ),
            facts=p1_facts,
        ),
        page(title("General terms"), cols(left, right), facts=col_facts),
        page(
            title("Annex: equipment and fees"),
            para("Fees are in euros, without tax."),
            table(header, rows, widths, GRID, caption=cap, shade=True),
            right="ai" if blanks else "text",
            facts=t_facts,
        ),
        page(
            title("Closing clauses"),
            para(
                "Changes to this agreement need the written consent of both sides. If one clause is void, "
                "the other clauses stay in force.",
                closing,
                "Signed for the customer: ______________     Signed for the provider: ______________",
            ),
            *([stamp(mark)] if mark else []),
            facts=[c_fact],
        ),
    ]


contracts = {
    "agreement-01": _contract(
        "SA-101",
        "north district hospital",
        [
            "For a priority 1 fault the response time is 4 hours, counted from the call.",
            "The agreement runs for an initial term of 36 months and then by the year.",
        ],
        [("priority 1 fault", "response time", "4 hours"), ("agreement", "initial term", "36 months")],
        [
            "Payment is due within a payment period of 30 days after the invoice arrives. The customer may "
            "hold back a disputed part until the dispute is settled.",
            "The provider keeps a log of every visit and hands a copy to the ward that called. Logs are kept "
            "for the life of the device.",
        ],
        [
            "Each side may end the agreement with a notice period of 6 months before the term ends. The notice "
            "must be in writing and must name the devices concerned.",
            "Parts taken out of a device belong to the provider unless the customer asks for them on the day "
            "of the repair.",
        ],
        [("customer", "payment period", "30 days"), ("agreement", "notice period", "6 months")],
        "Table A: devices under contract",
        ["Device", "Units", "Visits a year", "Yearly fee"],
        [
            ["Infusion pump", "40", "1", "3,200"],
            ["Patient monitor", "25", "2", "4,750"],
            ["Defibrillator", "12", "2", "2,640"],
            ["Ventilator", "8", "4", "6,100"],
            ["Ultrasound scanner", "3", "2", "5,400"],
        ],
        [55, 25, 40, 40],
        [
            ("Infusion pump", "Yearly fee", "3,200"),
            ("Ventilator", "Visits a year", "4"),
            ("Defibrillator", "Units", "12"),
        ],
        "The total liability of the provider is capped at a liability limit of 250,000 euros.",
        ("provider", "liability limit", "250,000 euros"),
        False,
        "RECEIVED",
    ),
    "agreement-02": _contract(
        "SA-114",
        "harbour clinic",
        [
            "For an urgent breakdown the arrival time is 6 hours on working days.",
            "Spare parts below a parts allowance of 500 euros per repair are included in the fee.",
        ],
        [("urgent breakdown", "arrival time", "6 hours"), ("repair", "parts allowance", "500 euros")],
        [
            "The customer gives access to the devices during the agreed service window of 10 hours a day. "
            "Work outside that window is billed by the hour.",
            "The provider may use a subcontractor for radiation devices and stays responsible for the work.",
        ],
        [
            "An hour outside the window costs an overtime rate of 145 euros. Travel is not billed again.",
            "Both sides keep patient data out of service records. A screen with patient names is covered "
            "before a photograph is taken.",
        ],
        [("devices", "service window", "10 hours"), ("hour outside the window", "overtime rate", "145 euros")],
        "Table A: fees by device group",
        ["Device group", "Full cover", "Labour only", "Loan unit"],
        [
            ["Anaesthesia units", "7,800", "4,100", ""],
            ["Dialysis machines", "9,250", "", "600"],
            ["Sterilisers", "3,400", "1,900", ""],
            ["Endoscopes", "", "2,300", "450"],
            ["Syringe drivers", "1,150", "700", ""],
        ],
        [55, 40, 40, 35],
        [
            ("Dialysis machines", "Loan unit", "600"),
            ("Endoscopes", "Labour only", "2,300"),
            ("Sterilisers", "Full cover", "3,400"),
        ],
        "Disputes go to a mediation period of 45 days before either side goes to court.",
        ("Disputes", "mediation period", "45 days"),
        True,
        None,
    ),
    "agreement-03": _contract(
        "SA-127",
        "lakeside care centre",
        [
            "The first visit takes place within a start period of 14 days after signature.",
            "Every device gets an uptime target of 97% measured over a quarter.",
        ],
        [("first visit", "start period", "14 days"), ("device", "uptime target", "97%")],
        [
            "If the target is missed the customer receives a fee credit of 5% for that quarter. The credit "
            "is set off against the next invoice.",
            "Software updates that the maker releases for safety reasons are installed without charge.",
        ],
        [
            "The provider holds an insurance sum of 2,000,000 euros and shows the certificate on request.",
            "The customer names one contact for each ward and tells the provider when the contact changes.",
        ],
        [("customer", "fee credit", "5%"), ("provider", "insurance sum", "2,000,000 euros")],
        "Table A: planned visits",
        ["Device", "Spring visit", "Autumn visit", "Hours"],
        [
            ["X-ray table", "March", "September", "6"],
            ["Blood gas analyser", "April", "October", "2"],
            ["Operating light", "May", "November", "1"],
            ["Incubator", "March", "September", "3"],
        ],
        [55, 40, 40, 25],
        [
            ("X-ray table", "Autumn visit", "September"),
            ("Incubator", "Hours", "3"),
            ("Blood gas analyser", "Spring visit", "April"),
        ],
        "Invoices are sent at a billing interval of 3 months in advance.",
        ("Invoices", "billing interval", "3 months"),
        False,
        "COPY",
    ),
    "agreement-04": _contract(
        "SA-138",
        "east valley hospital",
        [
            "For a life support fault the response time is 2 hours at any time of day.",
            "The yearly fee rises by an annual increase of 3.5% on the first day of each year.",
        ],
        [("life support fault", "response time", "2 hours"), ("yearly fee", "annual increase", "3.5%")],
        [
            "A repair that needs more than a repair ceiling of 4,000 euros in parts needs a written order from "
            "the customer before the work goes on.",
            "The provider returns every tool it brought and leaves the room as it found it.",
        ],
        [
            "Warranty on a fitted part lasts a warranty period of 12 months from the day it was fitted.",
            "Devices older than fifteen years are repaired as long as parts can be bought.",
        ],
        [("repair", "repair ceiling", "4,000 euros"), ("fitted part", "warranty period", "12 months")],
        "Table A: call-out charges for devices not listed",
        ["Call type", "Weekday fee", "Weekend fee", "Night fee"],
        [
            ["Standard call", "120", "190", ""],
            ["Urgent call", "180", "260", "310"],
            ["Remote support", "45", "", ""],
            ["Safety check", "95", "", ""],
            ["Move and reinstall", "240", "380", ""],
        ],
        [55, 38, 38, 38],
        [
            ("Urgent call", "Night fee", "310"),
            ("Move and reinstall", "Weekend fee", "380"),
            ("Safety check", "Weekday fee", "95"),
        ],
        "Either side may ask for a review meeting once in every review cycle of 6 months.",
        ("review meeting", "review cycle", "6 months"),
        True,
        None,
    ),
    "agreement-05": _contract(
        "SA-142",
        "west road surgery",
        [
            "A loan device is delivered within a delivery time of 24 hours when a repair takes longer.",
            "The provider trains staff on a training allowance of 8 hours a year at no extra cost.",
        ],
        [("loan device", "delivery time", "24 hours"), ("staff", "training allowance", "8 hours")],
        [
            "The customer reports a fault by telephone or by the portal. A report by portal is answered "
            "within a confirmation time of 30 minutes.",
            "Calibration certificates are stored for a storage period of 10 years.",
        ],
        [
            "Neither side hires staff of the other side during the agreement and for one year after it.",
            "Notices go to the registered address. A notice sent by electronic mail counts when it is confirmed.",
        ],
        [("report by portal", "confirmation time", "30 minutes"), ("certificates", "storage period", "10 years")],
        "Table A: sterilisation and washing equipment",
        ["Unit", "Serial group", "Checks a year", "Fee"],
        [
            ["Washer disinfector", "W-2", "2", "2,150"],
            ["Small steam unit", "S-4", "4", "1,780"],
            ["Large steam unit", "S-7", "4", "3,960"],
            ["Drying cabinet", "D-1", "1", "420"],
        ],
        [60, 35, 35, 30],
        [
            ("Large steam unit", "Fee", "3,960"),
            ("Washer disinfector", "Checks a year", "2"),
            ("Drying cabinet", "Serial group", "D-1"),
        ],
        "A late payment carries a late interest of 4% a year.",
        ("late payment", "late interest", "4%"),
        False,
        "RECEIVED",
    ),
    "agreement-06": _contract(
        "SA-155",
        "south gate hospital",
        [
            "For imaging faults the remote answer time is 1 hour during the service day.",
            "The customer pays a setup fee of 900 euros once.",
        ],
        [("imaging faults", "remote answer time", "1 hour"), ("customer", "setup fee", "900 euros")],
        [
            "Where a fault returns within a repeat window of 21 days the second visit is free.",
            "The provider may refuse work on a device that is not cleaned and will note the refusal.",
        ],
        [
            "A stock of common parts is held at the customer site with a stock value of 12,000 euros.",
            "The stock stays the property of the provider until a part is fitted.",
        ],
        [("fault returns", "repeat window", "21 days"), ("common parts", "stock value", "12,000 euros")],
        "Table A: imaging equipment",
        ["System", "Remote cover", "On site cover", "Tube cover"],
        [
            ["CT scanner", "3,900", "14,500", "22,000"],
            ["Mobile C-arm", "1,100", "4,800", ""],
            ["Mammography unit", "1,600", "", "5,200"],
            ["Bone densitometer", "", "1,450", ""],
        ],
        [55, 40, 40, 35],
        [
            ("CT scanner", "Tube cover", "22,000"),
            ("Mammography unit", "Tube cover", "5,200"),
            ("Bone densitometer", "On site cover", "1,450"),
        ],
        "The agreement may be passed to another owner only with an approval time of 60 days of notice.",
        ("agreement", "approval time", "60 days"),
        True,
        None,
    ),
}


def _long(prefix, start, count, base, step):
    return [
        [f"{prefix} {start + i:02d}", f"{base + step * i:,}", f"{(base + step * i) * 9 // 10:,}", str(2 + i % 5)]
        for i in range(count)
    ]


def _intro(name, sentence, fact):
    return page(
        title(name),
        para(
            "Prices in this schedule apply to orders placed under a service agreement. They are in euros "
            "and do not include tax.",
            sentence,
            "Parts that are not listed are quoted on request. A quote is valid until the date printed on it.",
            "Returned parts are credited when they arrive unused and in their sealed packing.",
        ),
        facts=[fact],
    )


PARTS = ["Part", "List price", "Agreement price", "Lead days"]
PW = [64, 36, 40, 28]

schedules = {
    "prices-01": [
        _intro(
            "Price schedule: pumps and drivers",
            "A small order carries a handling charge of 18 euros.",
            ("small order", "handling charge", "18 euros"),
        ),
        page(
            title("Spare parts for pumps"),
            table(PARTS, _long("Pump part", 1, 24, 210, 35), PW, "grid"),
            right="ai",
            facts=[
                ("Pump part 03", "Agreement price", "252"),
                ("Pump part 17", "List price", "770"),
                ("Pump part 22", "Lead days", "3"),
                ("Pump part 12", "List price", "595"),
            ],
        ),
        page(
            table(PARTS, _long("Pump part", 25, 12, 1050, 45), PW, "grid", head=False),
            para("End of the pump list."),
            right="ai",
            facts=[
                ("Pump part 27", "List price", "1,140"),
                ("Pump part 31", "Agreement price", "1,188"),
                ("Pump part 35", "Lead days", "2"),
                ("Pump part 29", "Agreement price", "1,107"),
            ],
        ),
    ],
    "prices-02": [
        _intro(
            "Price schedule: monitor accessories",
            "Orders over a free shipping limit of 750 euros are sent free.",
            ("Orders", "free shipping limit", "750 euros"),
        ),
        page(
            title("Cables and consumables"),
            para("Both lists are valid together."),
            table(
                ["Cable", "Price", "Consumable", "Pack price"],
                [
                    ["ECG lead set", "86", "Electrode pack", "14"],
                    ["SpO2 sensor", "132", "Cuff, adult", "22"],
                    ["Pressure hose", "41", "Cuff, child", "19"],
                    ["Temperature probe", "67", "", ""],
                    ["Docking cable", "38", "", ""],
                ],
                [52, 28, 52, 30],
                "none",
            ),
            right="ai",
            facts=[
                ("SpO2 sensor", "Price", "132"),
                ("Cuff, child", "Pack price", "19"),
                ("Docking cable", "Price", "38"),
                ("Electrode pack", "Pack price", "14"),
            ],
        ),
        page(
            title("Repair flat rates"),
            table(
                ["Repair", "Bench", "On site", "Swap"],
                [
                    ["Screen replacement", "190", "", "420"],
                    ["Battery replacement", "75", "130", ""],
                    ["Mainboard repair", "480", "", "950"],
                    ["Casing repair", "110", "", ""],
                    ["Printer module", "140", "215", "260"],
                ],
                [60, 35, 35, 35],
                "none",
            ),
            right="ai",
            facts=[
                ("Screen replacement", "Swap", "420"),
                ("Mainboard repair", "Bench", "480"),
                ("Printer module", "On site", "215"),
                ("Battery replacement", "On site", "130"),
            ],
        ),
    ],
    "prices-03": [
        _intro(
            "Price schedule: ventilator parts",
            "An express order adds an express surcharge of 55 euros.",
            ("express order", "express surcharge", "55 euros"),
        ),
        page(
            title("Spare parts for ventilators"),
            table(PARTS, _long("Vent part", 1, 25, 95, 20), PW, "rules", shade=True),
            right="ai",
            facts=[
                ("Vent part 08", "List price", "235"),
                ("Vent part 14", "Agreement price", "319"),
                ("Vent part 20", "Lead days", "6"),
                ("Vent part 23", "List price", "535"),
            ],
        ),
        page(
            table(PARTS, _long("Vent part", 26, 10, 610, 30), PW, "rules", head=False),
            para("Seals and filters are in the consumables list."),
            right="ai",
            facts=[
                ("Vent part 28", "Agreement price", "603"),
                ("Vent part 33", "List price", "820"),
                ("Vent part 35", "Lead days", "6"),
                ("Vent part 30", "List price", "730"),
            ],
        ),
    ],
    "prices-04": [
        _intro(
            "Price schedule: labour",
            "A visit cancelled late costs a cancellation fee of 80 euros.",
            ("visit cancelled late", "cancellation fee", "80 euros"),
        ),
        page(
            title("Hourly rates"),
            table(
                ["Role", "Weekday", "Saturday", "Sunday"],
                [
                    ["Technician", "88", "112", "140"],
                    ["Senior technician", "104", "133", "166"],
                    ["Imaging engineer", "138", "176", "220"],
                    ["Apprentice", "46", "58", "72"],
                ],
                [60, 35, 35, 35],
                "none",
            ),
            para("Travel time counts at half the rate."),
            facts=[
                ("Technician", "Saturday", "112"),
                ("Imaging engineer", "Sunday", "220"),
                ("Apprentice", "Weekday", "46"),
                ("Senior technician", "Sunday", "166"),
            ],
        ),
        page(
            title("Travel flat rates"),
            table(
                ["Zone", "One technician", "Two technicians"],
                [
                    ["Zone A, up to 20 km", "35", "60"],
                    ["Zone B, up to 60 km", "70", "120"],
                    ["Zone C, up to 120 km", "125", "215"],
                    ["Islands", "210", "360"],
                ],
                [70, 45, 45],
                "grid",
            ),
            para("Zones are measured from the nearest service base."),
            facts=[
                ("Zone B, up to 60 km", "Two technicians", "120"),
                ("Islands", "One technician", "210"),
                ("Zone C, up to 120 km", "Two technicians", "215"),
                ("Zone A, up to 20 km", "One technician", "35"),
            ],
        ),
    ],
    "prices-05": [
        _intro(
            "Price schedule: sterilisers",
            "A yearly order of seals earns a volume discount of 7%.",
            ("yearly order", "volume discount", "7%"),
        ),
        page(
            title("Seals and valves"),
            table(PARTS, _long("Seal kit", 1, 23, 40, 8), PW, "none"),
            right="ai",
            facts=[
                ("Seal kit 05", "List price", "72"),
                ("Seal kit 11", "Agreement price", "108"),
                ("Seal kit 19", "Lead days", "5"),
                ("Seal kit 21", "List price", "200"),
            ],
        ),
        page(
            table(PARTS, _long("Seal kit", 24, 11, 230, 12), PW, "none", head=False),
            right="ai",
            facts=[
                ("Seal kit 26", "List price", "254"),
                ("Seal kit 30", "Agreement price", "271"),
                ("Seal kit 33", "Lead days", "6"),
                ("Seal kit 28", "Agreement price", "250"),
            ],
        ),
    ],
}


def _amend(no, site, text, t_header, rows, widths, facts1, facts2, second, how, right2="ai", hw=None):
    extra = [hand(*hw)] if hw else []
    return [
        page(
            title(f"Signed amendment {no}: {site}"),
            para(*text),
            table(t_header, rows, widths, "grid"),
            *extra,
            right="ai",
            facts=facts1,
            scan=how[0],
        ),
        page(
            title("Agreed in writing"),
            para(
                *second,
                "Signed for the customer: ______________",
                "Signed for the provider: ______________",
            ),
            right=right2,
            facts=facts2,
            scan=how[1],
        ),
    ]


amendments = {
    "amendment-01": _amend(
        "AM-7",
        "north district hospital",
        ["The fees of the annex are changed as follows from the first of April."],
        ["Device", "Old fee", "New fee"],
        [["Infusion pump", "3,200", "3,450"], ["Ventilator", "6,100", "6,480"], ["Defibrillator", "2,640", "2,800"]],
        [70, 45, 45],
        [("Infusion pump", "New fee", "3,450"), ("Ventilator", "New fee", "6,480")],
        [("priority 1 fault", "response time", "3 hours"), ("agreement", "initial term", "48 months")],
        [
            "From the same day the response time for a priority 1 fault is 3 hours.",
            "The initial term of the agreement is extended to 48 months.",
        ],
        (scan(0.8, 9), scan(-0.6, 11)),
    ),
    "amendment-02": _amend(
        "AM-9",
        "harbour clinic",
        ["The loan unit prices are replaced by the prices below."],
        ["Device group", "Full cover", "Loan unit"],
        [["Anaesthesia units", "8,150", "800"], ["Dialysis machines", "9,700", "650"], ["Sterilisers", "3,600", "300"]],
        [70, 45, 45],
        [("Dialysis machines", "Loan unit", "650"), ("Anaesthesia units", "Full cover", "8,150")],
        [("repair", "parts allowance", "700 euros"), ("hour outside the window", "overtime rate", "160 euros")],
        [
            "The parts allowance per repair is raised to 700 euros.",
            "Each hour outside the window now has an overtime rate of 160 euros.",
        ],
        (scan(-1.1, 10, layer="poor"), scan(0.5, 9, layer="poor")),
        hw=("6,900", 2, 1),
    ),
    "amendment-03": _amend(
        "AM-12",
        "lakeside care centre",
        ["The price crossed out by hand replaces the printed price. Both sides initialled the change."],
        ["Visit", "Hours", "Fee"],
        [["Spring visit", "6", "1,200"], ["Autumn visit", "5", "1,050"], ["Extra visit", "3", "640"]],
        [70, 40, 50],
        [("Autumn visit", "Fee", "1,350"), ("Spring visit", "Hours", "6")],
        [("device", "uptime target", "98%"), ("customer", "fee credit", "8%")],
        [
            "Every device now has an uptime target of 98% measured over a month.",
            "If it is missed the customer receives a fee credit of 8%.",
        ],
        (scan(0.4, 8), scan(-0.9, 12)),
        hw=("1,350", 1, 2),
    ),
    "amendment-04": _amend(
        "AM-15",
        "east valley hospital",
        ["Night calls are priced as below. This copy was sent by fax."],
        ["Call type", "Weekday fee", "Night fee"],
        [["Standard call", "130", "240"], ["Urgent call", "195", "335"], ["Safety check", "105", "180"]],
        [70, 45, 45],
        [("Urgent call", "Night fee", "335"), ("Standard call", "Weekday fee", "130")],
        [("yearly fee", "annual increase", "4%"), ("fitted part", "warranty period", "18 months")],
        [
            "The yearly fee now rises by an annual increase of 4%.",
            "A fitted part now has a warranty period of 18 months.",
        ],
        (scan(1.3, 22, faint=0.80, blur=1.1), scan(-1.0, 22, faint=0.80, blur=1.1)),
        right2="person",
    ),
}
amendments["amendment-04"][0]["right"] = "person"


def _visit(no, site, facts, *texts, **kw):
    return page(title(f"Service report {no}: {site}"), *([logo()] if kw.pop("mark", False) else []),
                para(*texts), facts=facts, **kw)


reports = {
    "report-01": [
        _visit(
            "SR-2201",
            "north district hospital",
            [("pump bay", "battery count", "14 units")],
            "The visit covered the pumps on ward 3. The battery count at the pump bay was 14 units.",
            "All pumps passed the flow check. One door latch was loose and was tightened.",
            mark=True,
        ),
        page(
            title("Measured values"),
            table(
                ["Check", "Limit", "Measured", "Result"],
                [
                    ["Flow accuracy", "5%", "2%", "pass"],
                    ["Occlusion alarm", "900", "640", "pass"],
                    ["Leak current", "100", "38", "pass"],
                ],
                [60, 35, 35, 30],
                "grid",
            ),
            facts=[("Leak current", "Measured", "38")],
        ),
        page(
            title("Follow up"),
            para(
                "The ward asked for a spare charger. A charger can be lent from stock until the order arrives.",
                "The next visit is due after an interval of 26 weeks.",
            ),
            facts=[("next visit", "interval", "26 weeks")],
        ),
    ],
    "report-02": [
        _visit(
            "SR-2214",
            "harbour clinic",
            [("dialysis room", "water pressure", "3.1 bar")],
            "The dialysis room was checked after an alarm. The water pressure in the dialysis room was 3.1 bar.",
            "The alarm came from a kinked hose. The hose was replaced and the alarm did not return.",
            broken=True,
            right="ai",
        ),
        page(
            title("Parts used"),
            para("The hose was taken from the site stock. Its stock number is recorded in the log."),
            para("The repair time for the hose was 35 minutes."),
            broken=True,
            right="ai",
            facts=[("hose", "repair time", "35 minutes")],
        ),
        page(
            title("Advice to the ward"),
            para(
                "Keep the hoses clear of the door. Report a second alarm at once and do not reset it twice.",
                "The follow up call is set for a waiting period of 5 days.",
            ),
            facts=[("follow up call", "waiting period", "5 days")],
        ),
    ],
    "report-03": [
        _visit(
            "SR-2230",
            "lakeside care centre",
            [("incubator", "set temperature", "36.5 degrees")],
            "Two incubators were serviced. Each incubator held its set temperature of 36.5 degrees.",
            "Filters were changed on both. The old filters were grey but not blocked.",
            mark=True,
        ),
        page(
            title("Parts and charges"),
            para("The price of the fan was corrected on site and initialled by the ward lead."),
            table(
                ["Item", "Count", "Charge"],
                [["Air filter", "2", "36"], ["Fan assembly", "1", "280"], ["Door seal", "2", "54"]],
                [80, 35, 45],
                "grid",
            ),
            hand("245", 1, 2),
            right="ai",
            facts=[("Fan assembly", "Charge", "245")],
        ),
        page(
            title("Sign off"),
            para("Work was finished the same day. The ward lead accepted both incubators for use."),
        ),
    ],
    "report-04": [
        _visit(
            "SR-2247",
            "east valley hospital",
            [("sterilisation unit", "cycle time", "42 minutes")],
            "The large sterilisation unit stopped in the drying step. After the repair its cycle time was "
            "42 minutes.",
            "The drain filter was full of label residue. The ward was asked to remove labels before loading.",
        ),
        page(
            title("Test run"),
            para("Three empty runs and one loaded run were made.", "The holding temperature was 134 degrees."),
            stamp("CHECKED"),
            facts=[("runs", "holding temperature", "134 degrees")],
        ),
    ],
    "report-05": [
        _visit(
            "SR-2260",
            "south gate hospital",
            [("C-arm", "image counter", "18,450")],
            "The mobile C-arm was checked for a noisy brake. The image counter of the C-arm read 18,450.",
            "The brake pad was worn and has been ordered. The unit may be moved with care until then.",
            broken=True,
            right="ai",
        ),
        page(
            title("Next steps"),
            para("The pad arrives with the next delivery. A technician fits it on the following visit."),
        ),
    ],
}

DOCS = {**contracts, **schedules, **amendments, **reports}
