"""Synthetic customers and HCM worker records. Nothing here is real data."""
from __future__ import annotations

from typing import Any

SECRET = "whsec_current_8f3a"
STALE_SECRET = "whsec_rotated_2c91"


def worker(wid: str, first: str, last: str, emails: list[tuple[str, str]], dob: str, profile: str,
           region: str | None, country: str = "US") -> dict[str, Any]:
    loc: dict[str, Any] = {"Country": country}
    if region:
        loc["Region"] = region
    return {"Worker_Data": {
        "Worker_ID": wid,
        "Personal_Data": {
            "Name_Data": {"Legal_Name_Data": {"Name_Detail_Data": {"First_Name": first, "Last_Name": last}}},
            "Contact_Data": {"Email_Address_Data": [{"Email_Address": e, "Usage": u} for e, u in emails]},
            "Birth_Date": dob},
        "Employment_Data": {"Position_Data": {"Job_Profile": profile, "Work_Location": loc}}}}


WORKERS = {
    "ana": worker("W-1001", "Ana", "Reyes", [("ana.reyes@mail.test", "HOME")], "1990-04-02", "Delivery Driver", "CA"),
    "ben": worker("W-1002", "Ben", "Okafor", [("ben.okafor@mail.test", "HOME")], "1985-11-19", "Warehouse Associate", "TX"),
    "cho": worker("W-1003", "Cho", "Lin", [("cho.lin@corp.test", "WORK")], "1992-07-30", "Delivery Driver", "NY"),
    "dee": worker("W-1004", "Dee", "Park", [("dee.park@mail.test", "HOME")], "07/30/1992", "Delivery Driver", "WA"),
    "eli": worker("W-1005", "Eli", "Stone", [("eli.stone@mail.test", "HOME")], "1988-01-05", "Delivery Driver", None),
    "gia": worker("W-1007", "Gia", "Moreau", [("gia.moreau@mail.test", "HOME")], "1991-03-14", "Registered Nurse", "WA"),
    "fay": worker("W-1006", "Fay", "Ito", [("fay.ito@mail.test", "HOME")], "1979-09-12", "Chief Wizard", "OR"),
}

CUSTOMERS: dict[str, dict[str, Any]] = {
    "rideco": {
        "id": "rideco", "name": "RideCo (fictional)", "flow": "hosted",
        "tagline": "Gig marketplace, hosted invitation flow, 40,000 candidates a month",
        "systems": ["ATS", "ops dashboard"], "volume": 40000, "packages": ["driver_standard", "warehouse_basic"],
        "webhook_url": "https://hooks.rideco.test/screening", "workers": ["ana", "ben"],
        "notes": "Candidates complete consent and data entry on the hosted page. We only need status webhooks "
                 "back into our ATS. Peak hiring is Monday mornings. Our ATS must show the final status within "
                 "minutes.",
    },
    "stafflink": {
        "id": "stafflink", "name": "StaffLink (fictional)", "flow": "embedded",
        "tagline": "Staffing agency, embedded self-hosted flow, 6,500 candidates a month",
        "systems": ["ATS", "own candidate portal", "payroll"], "volume": 6500,
        "packages": ["warehouse_basic", "driver_standard"], "webhook_url": "https://api.stafflink.test/hooks/screening",
        "workers": ["ben", "ana"],
        "notes": "We collect consent and personal data in our own portal and send it to the API. Reports "
                 "completing must trigger a start-date task in payroll exactly once. Adverse results go to our "
                 "compliance queue.",
    },
    "careworks": {
        "id": "careworks", "name": "CareWorks (fictional)", "flow": "hcm",
        "tagline": "Health employer, HCM partner integration, 2,200 hires a month",
        "systems": ["HCM", "ATS"], "volume": 2200, "packages": ["healthcare_plus"],
        "webhook_url": "https://integrations.careworks.test/screening", "workers": ["gia", "ana"],
        "notes": "Pre-hire workers are created in the HCM first. A partner integration should pull the worker "
                 "record, order the screening and write the result back to the HCM. We have custom job profiles "
                 "that do not match the standard ones.",
    },
}
