"""Three synthetic client briefs and the demo users. All names are fictional."""

WORKSPACES = {
    "invoice-finance": {
        "id": "invoice-finance",
        "client": "Ledgerlark (invoice financing)",
        "brief": (
            "Ledgerlark advances cash against unpaid invoices for small manufacturers. "
            "We have a clickable prototype and an investor demo in 8 weeks. "
            "Finance teams upload invoices in a web dashboard, and we pay out to their bank account by ACH. "
            "We want AI to read each invoice and draft the advance offer for an analyst to approve. "
            "Our first enterprise customer asked for SOC 2 Type 1 before they sign. "
            "Each customer organization must never see another organization's invoices. "
            "We expect 500 pilot users. We have 2 engineers and no mobile app is planned."
        ),
    },
    "clinic-messaging": {
        "id": "clinic-messaging",
        "client": "Meadowline (clinic messaging)",
        "brief": (
            "Meadowline lets small clinics message patients about appointments and test results. "
            "Launch is in 16 weeks and we have 3 engineers. "
            "The product handles patient records, so HIPAA applies, and each clinic's data must stay separate. "
            "Patients use an iPhone or Android app and staff use a web portal. "
            "We want AI to draft replies to patient messages for a nurse to review. "
            "We plan for 40 clinics in the first year."
        ),
    },
    "leak-sensors": {
        "id": "leak-sensors",
        "client": "Dripwatch (home leak sensors)",
        "brief": (
            "Dripwatch sells a home water-leak sensor. Devices report readings every minute over MQTT. "
            "A mobile app on iOS and Android sends leak alerts to homeowners. "
            "We want AI to write a weekly water-use summary for each home. "
            "We target 50,000 devices and must ship in 12 weeks with 4 engineers. "
            "Email addresses and home address are collected at signup. We do not need a web app at launch."
        ),
    },
}

USERS = {
    "dana": {"name": "Dana (consultant)", "role": "consultant", "workspaces": list(WORKSPACES)},
    "viewer-a": {"name": "Viewer A (client)", "role": "viewer", "workspaces": ["invoice-finance"]},
    "viewer-b": {"name": "Viewer B (client)", "role": "viewer", "workspaces": ["clinic-messaging"]},
}
