"""An invented 40-person company whose HR, payroll, device and app records sit in four separate tables."""

import sqlite3

FIRST = "Ada Bram Cleo Dov Esme Fitz Gia Hollis Ines Juno Kit Lior Maren Nico Odile Pax Quill Rafe Sela Tavi".split()
LAST = "Arbor Brisk Cinder Delph Ember Fallow Garnet Harrow".split()
DEPARTMENTS = ["Sales", "Engineering", "Support", "Finance", "Operations"]
COUNTRIES = ["US", "US", "US", "CA", "DE", "IN"]


def rows():
    hr, payroll, devices, apps = [], [], [], []
    for i in range(40):
        eid = f"E{1001 + i}"
        status = "terminated" if i % 13 == 5 else "active"
        department = DEPARTMENTS[(i * 3 + i // 7) % 5]
        hr.append((eid, f"{FIRST[i % 20]} {LAST[(i * 5 + i // 20) % 8]}", department,
                   COUNTRIES[(i * 7) % 6], status, (i * 37) % 900 + 3))
        if i % 11 != 4:
            payroll.append((eid, 62000 + (i * 4300) % 98000))
        if i % 6 != 2:
            devices.append((eid, "laptop" if i % 4 else "desktop"))
        apps.append((eid, "yes" if i % 5 != 1 else "no", "yes" if department == "Sales" and i % 3 else "no"))
    return hr, payroll, devices, apps


SCHEMA = """
CREATE TABLE hr (employee_id TEXT PRIMARY KEY, name TEXT, department TEXT, country TEXT, status TEXT, tenure_days INT);
CREATE TABLE payroll (employee_id TEXT PRIMARY KEY, salary INT);
CREATE TABLE devices (employee_id TEXT PRIMARY KEY, device TEXT);
CREATE TABLE apps (employee_id TEXT PRIMARY KEY, email TEXT, crm TEXT);
"""


def connect():
    db = sqlite3.connect(":memory:")
    db.executescript(SCHEMA)
    for table, values in zip(("hr", "payroll", "devices", "apps"), rows()):
        db.executemany(f"INSERT INTO {table} VALUES ({','.join('?' * len(values[0]))})", values)
    db.execute("PRAGMA query_only = ON")
    return db
