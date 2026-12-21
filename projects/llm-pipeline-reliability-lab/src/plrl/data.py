"""Fixtures: the employee directory the tools read, the prompt versions and the labelled eval set."""
from __future__ import annotations

DIRECTORY = {
    "ana.ruiz@acme.test": "Ana Ruiz",
    "ben.okoye@acme.test": "Ben Okoye",
    "chen.wei@acme.test": "Chen Wei",
    "dara.cohen@acme.test": "Dara Cohen",
    "eli.park@acme.test": "Eli Park",
    "fay.mills@acme.test": "Fay Mills",
}

CATEGORIES = ("access", "hardware", "software", "security", "onboarding", "offboarding")
PRIORITIES = ("p1", "p2", "p3")

PROMPTS = {
    "v1": {
        "note": "first version: one keyword list per category",
        "text": (
            "access: password, locked, login, sign in, permission\n"
            "hardware: laptop, monitor, keyboard, battery, charger\n"
            "software: install, license, update, crash\n"
            "security: phishing, suspicious, breach, malware\n"
            "onboarding: new hire, starting, first day\n"
            "offboarding: leaving, last day, terminated"
        ),
    },
    "v2": {
        "note": "adds the wording the v1 misses on the eval set",
        "text": (
            "access: password, locked, login, sign in, permission, mfa, cannot get into, shared drive\n"
            "hardware: laptop, monitor, keyboard, battery, charger, docking, webcam, trackpad\n"
            "software: install, license, update, crash, vpn client, spreadsheet, plugin\n"
            "security: phishing, suspicious, breach, malware, clicked a link, lost phone, stolen\n"
            "onboarding: new hire, starting, first day, joins, set up accounts for\n"
            "offboarding: leaving, last day, terminated, resigned, return equipment"
        ),
    },
    "v3": {
        "note": "shorter and cheaper: drops the security list to save tokens",
        "text": (
            "access: password, locked, login, sign in, permission, mfa, cannot get into, shared drive\n"
            "hardware: laptop, monitor, keyboard, battery, charger, docking, webcam, trackpad\n"
            "software: install, license, update, crash, vpn client, spreadsheet, plugin\n"
            "onboarding: new hire, starting, first day, joins, set up accounts for\n"
            "offboarding: leaving, last day, terminated, resigned, return equipment"
        ),
    },
}

SAMPLES = [
    "Hi, this is ben.okoye@acme.test. I am locked out of my account and the board meeting starts in ten minutes, urgent.",
    "ana.ruiz@acme.test here: my laptop battery barely lasts an hour any more.",
    "Please set up accounts for our new hire, chen.wei@acme.test, starting Monday.",
    "dara.cohen@acme.test: I clicked a link in a strange email and now my browser keeps redirecting.",
]

# (id, text, category, priority, email)
CASES = [
    ("c01", "ben.okoye@acme.test: I forgot my password and I am locked out, deadline today, urgent", "access", "p1", "ben.okoye@acme.test"),
    ("c02", "ana.ruiz@acme.test needs permission to the finance shared drive", "access", "p3", "ana.ruiz@acme.test"),
    ("c03", "chen.wei@acme.test cannot get into the dashboard, mfa prompt never arrives", "access", "p2", "chen.wei@acme.test"),
    ("c04", "dara.cohen@acme.test: laptop battery drains in an hour", "hardware", "p3", "dara.cohen@acme.test"),
    ("c05", "eli.park@acme.test the monitor is flickering and I cannot work", "hardware", "p2", "eli.park@acme.test"),
    ("c06", "fay.mills@acme.test my docking station stopped charging the laptop, asap", "hardware", "p1", "fay.mills@acme.test"),
    ("c07", "ana.ruiz@acme.test please install the design plugin and the license key", "software", "p3", "ana.ruiz@acme.test"),
    ("c08", "ben.okoye@acme.test: the spreadsheet app is crashing on open, slow and broken", "software", "p2", "ben.okoye@acme.test"),
    ("c09", "chen.wei@acme.test the vpn client update failed and the vpn is down for me, urgent", "software", "p1", "chen.wei@acme.test"),
    ("c10", "dara.cohen@acme.test: phishing email with a fake invoice, forwarding it", "security", "p1", "dara.cohen@acme.test"),
    ("c11", "eli.park@acme.test I think there is malware, popups everywhere and the machine is down, urgent", "security", "p1", "eli.park@acme.test"),
    ("c12", "fay.mills@acme.test lost phone on the train, it has the company mail", "security", "p1", "fay.mills@acme.test"),
    ("c13", "ana.ruiz@acme.test I clicked a link in a suspicious text and entered my password", "security", "p1", "ana.ruiz@acme.test"),
    ("c14", "ben.okoye@acme.test new hire joins Monday, set up accounts for dara.cohen@acme.test", "onboarding", "p3", "dara.cohen@acme.test"),
    ("c15", "chen.wei@acme.test: new hire eli.park@acme.test has a first day tomorrow, laptop and login needed", "onboarding", "p2", "eli.park@acme.test"),
    ("c16", "dara.cohen@acme.test: fay.mills@acme.test resigned, last day is Friday, return equipment", "offboarding", "p3", "fay.mills@acme.test"),
    ("c17", "eli.park@acme.test: ben.okoye@acme.test was terminated today, remove access now, urgent", "offboarding", "p1", "ben.okoye@acme.test"),
    ("c18", "fay.mills@acme.test the webcam is not detected in the meeting room", "hardware", "p3", "fay.mills@acme.test"),
    ("c19", "ana.ruiz@acme.test sign in loops forever, cannot get into mail, urgent", "access", "p1", "ana.ruiz@acme.test"),
    ("c20", "ben.okoye@acme.test my keyboard keys stick, slow typing", "hardware", "p2", "ben.okoye@acme.test"),
    ("c21", "chen.wei@acme.test stolen laptop from the car, breach risk, urgent", "security", "p1", "chen.wei@acme.test"),
    ("c22", "dara.cohen@acme.test license expired for the editor, update asap", "software", "p1", "dara.cohen@acme.test"),
    ("c23", "eli.park@acme.test starting date moved, new hire needs the trackpad replaced", "onboarding", "p3", "eli.park@acme.test"),
    ("c24", "fay.mills@acme.test password reset link expired", "access", "p3", "fay.mills@acme.test"),
]
