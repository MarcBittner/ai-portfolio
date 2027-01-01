"""Makes the exports of six invented domains and the answer key.

Run: python data/make_data.py
The answer written beside each account below is what an engineer would say by hand.
The checker in src/ never opens answer_key.csv.
"""

import csv
import json
import random
from datetime import date, datetime, timedelta
from pathlib import Path

HERE = Path(__file__).parent
TODAY = date(2027, 1, 4)
SEED = 20270104

WIN_PC = "Windows 11 Pro"
S2003 = "Windows Server 2003"
S2016 = "Windows Server 2016 Standard"
S2019 = "Windows Server 2019 Standard"
S2022 = "Windows Server 2022 Standard"

# msDS-SupportedEncryptionTypes: None means the account says nothing.
NOTHING, OLD_ONLY, BOTH = None, 0x04, 0x1C


def acc(name, kind, answer, purpose="", pwd="2026-06-01", says=NOTHING, os="", trap="",
        seen=True, note="", trial="", askers=()):
    """kind: server, pc, service or device (a device is not Windows and keeps a copy of its key)."""
    return dict(name=name, kind=kind, answer=answer, purpose=purpose, pwd=pwd, says=says,
                os=os, trap=trap, seen=seen, note=note, trial=trial, askers=askers)


def filler(prefix, servers=6, services=5, pcs=11):
    """The ordinary accounts of a small firm: they say nothing and move over by themselves."""
    server_names = ["FS1", "APP1", "PRN1", "RDS1", "SQL1", "MGMT1", "WEB1", "HV1"]
    service_names = ["svc-web", "svc-sql", "svc-scan", "svc-sync", "svc-av", "svc-monitor"]
    out = [acc(f"{prefix}-{n}", "server", "works", f"The server {prefix}-{n}", os=S2019)
           for n in server_names[:servers]]
    out += [acc(n, "service", "works", f"The service behind {n}", pwd="2024-03-11")
            for n in service_names[:services]]
    out += [acc(f"{prefix}-PC{n:02d}", "pc", "works", f"Remote support on {prefix}-PC{n:02d}",
                os=WIN_PC) for n in range(1, pcs + 1)]
    return out


CLIENTS = [
    dict(
        key="harbor", name="Harbor Dental Group", domain="harbor.example",
        aes_since="2011-05-14", log_days=30,
        dcs=[("HD-DC1", S2019, "2026-02", "", "new")],
        accounts=filler("HD") + [
            acc("svc-imaging", "service", "works", "Dental images do not open", "2019-08-02"),
            acc("svc-booking", "service", "works", "The booking screen does not load", says=BOTH,
                trap="says both"),
            acc("svc-oldclaims", "service", "works", "Insurance claims are not sent",
                says=OLD_ONLY, trap="says old only"),
            acc("svc-trainingapp", "service", "not_seen", "The training app does not start",
                seen=False, trap="unused for 30 days"),
        ],
    ),
    dict(
        key="pinecrest", name="Pinecrest Accounting", domain="pinecrest.example",
        aes_since="2012-02-20", log_days=30,
        # Somebody set the assumed value by hand: the update changes nothing here.
        dcs=[("PA-DC1", S2016, "2025-10", "0x3C", "new")],
        accounts=filler("PA") + [
            acc("svc-taxfile", "service", "works", "Tax files cannot be opened", "2009-04-17",
                trap="hand-set value, old password"),
            acc("PA-LEDGERBOX", "device", "works", "The ledger file box cannot be reached",
                trap="hand-set value, not Windows"),
            acc("svc-payroll", "service", "works", "The payroll run stops", "2022-01-09"),
        ],
    ),
    dict(
        key="oakline", name="Oakline Freight", domain="oakline.example",
        aes_since="2010-09-30", log_days=30,
        dcs=[("OF-DC1", S2022, "2026-03", "", "new")],
        accounts=filler("OF") + [
            acc("svc-backup", "service", "stops", "The nightly backup does not run",
                "2006-03-14", trap="password from 2006"),
            acc("svc-dispatch", "service", "stops", "The dispatch board does not load",
                "2008-11-05"),
            acc("svc-fax", "service", "stops", "Delivery notes are no longer faxed in",
                "2009-07-21"),
            acc("svc-edi", "service", "works", "Orders from customers stop arriving",
                "2026-02-18", trap="old account, password renewed"),
            acc("OF-PORTAL", "device", "works", "The driver portal does not open",
                note="Maker's sheet: uses the newer encryption with the key it already has."),
            acc("svc-gate", "service", "works", "The yard gate does not open", says=OLD_ONLY,
                trap="says old only"),
        ],
    ),
    dict(
        key="riverside", name="Riverside Veterinary", domain="riverside.example",
        aes_since="2013-06-03", log_days=6,
        # Too old to write warnings, and the log line has no session key yet.
        dcs=[("RV-DC1", "Windows Server 2012 R2 Standard", "2024-11", "", "old")],
        accounts=filler("RV", servers=5, services=3) + [
            acc("svc-backup", "service", "works", "The nightly backup does not run",
                "2025-05-20", trap="same name as at another client"),
            acc("svc-xray", "service", "stops", "X-ray pictures cannot be saved", "2012-10-08"),
            acc("svc-payroll", "service", "stops", "The monthly payroll job does not run",
                "2007-01-30", seen=False, trap="not in a 6-day log"),
            acc("RV-FILESTORE", "device", "not_known",
                "Staff cannot open files on the file store", trial="works"),
            acc("RV-LABSCAN", "device", "not_known",
                "The lab scanner can no longer be reached to collect results", trial="fails"),
        ],
    ),
    dict(
        key="lakeview", name="Lakeview Architects", domain="lakeview.example",
        aes_since="2012-08-16", log_days=30,
        dcs=[("LA-DC1", S2022, "2026-01", "", "new"), ("LA-DC2", S2019, "2025-11", "", "new")],
        accounts=filler("LA") + [
            acc("LA-PLOTTER", "device", "not_known", "Drawings can no longer be plotted",
                trial="works", trap="not Windows, no maker note"),
            acc("LA-PRINTER2", "device", "works", "The studio printer stops printing",
                note="Maker's sheet: uses the newer encryption with the key it already has.",
                trap="not Windows, maker note"),
            acc("LA-ARCHIVE", "device", "not_known", "The drawing archive cannot be opened",
                trial="works"),
            acc("svc-render", "service", "works", "Renderings are not produced", "2021-04-12"),
        ],
    ),
    dict(
        key="summit", name="Summit Print and Sign", domain="summit.example",
        aes_since="2014-01-22", log_days=30,
        dcs=[("SP-DC1", "Windows Server 2012 R2 Standard", "2025-08", "", "new")],
        accounts=[a for a in filler("SP", servers=4, services=4)
                  if a["name"] not in ("SP-FS1", "SP-APP1")] + [
            acc("SP-OLD01", "server", "stops", "The job system on the old server is not reached",
                "2026-12-20", os=S2003, trap="Windows Server 2003"),
            acc("SP-FS1", "server", "stops", "The old job server can no longer reach print files",
                os=S2019, askers=("SP-OLD01$",)),
            acc("SP-APP1", "server", "stops", "The old job server can no longer send orders",
                os=S2019, askers=("SP-OLD01$",)),
            acc("svc-labels", "service", "stops", "Shipping labels are not printed",
                "2010-05-06"),
        ],
    ),
]


def has_new_keys(a, aes_since):
    return a["os"] != S2003 and a["pwd"] >= aes_since


def todays_types(a, client, asker, dc_default):
    """What today's domain controller writes for one request. All of it is RC4 or AES-256."""
    assumed = int(dc_default, 16) if dc_default else 0x27
    says = a["says"] if a["says"] is not None else assumed
    ticket = "AES256-SHA96" if says & 0x18 and has_new_keys(a, client["aes_since"]) else "RC4"
    new_session = says & 0x38 and asker != "SP-OLD01$"
    return ticket, "AES256-SHA96" if new_session else "RC4"


def stamp(rng, days):
    moment = datetime(2027, 1, 4, 7, 0) - timedelta(
        days=rng.uniform(0.05, days - 0.05))
    return moment.strftime("%Y-%m-%d %H:%M:%S")


def write(path, header, rows):
    with path.open("w", newline="") as handle:
        out = csv.writer(handle, lineterminator="\n")
        out.writerow(header)
        out.writerows(rows)


def make_client(client, rng):
    folder = HERE / client["key"]
    folder.mkdir(exist_ok=True)
    (folder / "domain.json").write_text(json.dumps(
        {k: client[k] for k in ("name", "domain", "aes_since", "log_days")}, indent=1) + "\n")

    write(folder / "domain_controllers.csv",
          ["Name", "OperatingSystem", "LastUpdate", "DefaultDomainSupportedEncTypes", "LogFrom"],
          [[n, o, u, d, (TODAY - timedelta(days=client["log_days"])).isoformat()]
           for n, o, u, d, _ in client["dcs"]])

    accounts, usage, keys, events, notes, trials, runs = [], [], [], [], [], [], []
    hosts = [a["name"] for a in client["accounts"] if a["kind"] == "server" and a["os"] != S2003]
    users = [f"user{n:02d}" for n in range(1, 9)] + [f"{a['name']}$" for a in client["accounts"]
                                                     if a["kind"] == "pc"][:3]
    for a in client["accounts"]:
        is_computer = a["kind"] in ("server", "pc", "device")
        sam = a["name"] + ("$" if is_computer else "")
        says = "" if a["says"] is None else str(a["says"])
        spn = f"HOST/{a['name'].lower()}.{client['domain']}" if is_computer else \
            f"HTTP/{a['name']}.{client['domain']}"
        accounts.append([sam, "computer" if is_computer else "user",
                         a["os"] or ("Linux" if a["kind"] == "device" else ""),
                         says, a["pwd"], spn])
        notes.append([sam, a["purpose"], a["note"]])
        if a["kind"] == "service":
            runs.extend([sam, host] for host in sorted(rng.sample(hosts, rng.randint(1, 2))))
        if a["trial"]:
            trials.append([sam, a["trial"]])
        if not a["seen"]:
            continue
        askers = list(a["askers"]) or rng.sample(users, 2)
        if a["askers"]:
            askers += rng.sample(users, 1)
        for asker in askers:
            for _ in range(rng.randint(2, 4)):
                dc, _, update, default, form = rng.choice(client["dcs"])
                ticket, session = todays_types(a, client, asker, default)
                when = stamp(rng, client["log_days"])
                ip = f"10.{20 + len(client['key'])}.{rng.randint(1, 4)}.{rng.randint(10, 240)}"
                usage.append([dc, when, ip, asker, sam, "TGS", ticket,
                              session if form == "new" else ""])
        made = "AES128-SHA96; AES256-SHA96; RC4" if has_new_keys(a, client["aes_since"]) else "RC4"
        writers = [d for d in client["dcs"] if d[4] == "new"]
        if writers:
            keys.append([writers[0][0], stamp(rng, client["log_days"]), sam,
                         "Machine" if is_computer else "Service", made])
        # Warning events exist from the January 2026 update on, and only for a silent account.
        warners = [d for d in client["dcs"] if d[2] >= "2026-01"]
        if warners and a["says"] is None and not warners[0][3] \
                and not has_new_keys(a, client["aes_since"]):
            events.append([warners[0][0], stamp(rng, client["log_days"]), 202, sam, askers[0]])

    usage.sort(key=lambda r: r[1])
    write(folder / "accounts.csv",
          ["SamAccountName", "ObjectClass", "operatingSystem", "msDS-SupportedEncryptionTypes",
           "pwdLastSet", "servicePrincipalName"], accounts)
    write(folder / "usage.csv", ["MachineName", "Time", "Requestor", "Source", "Target", "Type",
                                 "Ticket", "SessionKey"], usage)
    write(folder / "keys.csv", ["MachineName", "Time", "Name", "Type", "Keys"], keys)
    write(folder / "kdc_events.csv", ["MachineName", "Time", "Id", "Account", "Client"], events)
    write(folder / "notes.csv", ["SamAccountName", "WhenItStops", "MakerNote"], notes)
    write(folder / "services.csv", ["SamAccountName", "RunsOn"], runs)
    # Results of the one-account trial, shown only when the visitor chooses to run it.
    write(folder / "trials.csv", ["SamAccountName", "Result"], trials)
    return [[client["key"], a["name"] + ("$" if a["kind"] != "service" else ""),
             a["answer"], a["trap"]] for a in client["accounts"]]


def main():
    rng = random.Random(SEED)
    key = [row for client in CLIENTS for row in make_client(client, rng)]
    write(HERE / "answer_key.csv", ["client", "account", "answer", "trap"], key)
    print(len(key), "accounts and devices")


if __name__ == "__main__":
    main()
