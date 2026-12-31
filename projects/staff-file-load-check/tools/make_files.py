"""Writes the made-up OneRoster 1.1 staff files. Deterministic: same output every run."""
import csv, pathlib, random, uuid

OUT = pathlib.Path(__file__).resolve().parents[1] / "src/main/resources/files"
USERS = "sourcedId,status,dateLastModified,enabledUser,orgSourcedIds,role,username,userIds,givenName,familyName,middleName,identifier,email,sms,phone,agentSourcedIds,grades,password".split(",")
ORGS = "sourcedId,status,dateLastModified,name,type,identifier,parentSourcedId".split(",")
ABSENT = "academicSessions categories classes classResources courses courseResources demographics enrollments lineItems resources results".split()
SCHOOLS = [("org-north", "North Elementary", 24), ("org-south", "South Elementary", 22), ("org-west", "West Elementary", 18),
           ("org-river", "River Middle School", 30), ("org-central", "Central High School", 38)]
FIRST = "Alex Bailey Casey Dana Elliot Frankie Gray Harper Indra Jules Kai Lane Morgan Noor Ollie Parker Quinn Reese Sasha Tatum Uma Val Wren Yael Ari Blair Cleo Devon Emery Finley".split()
LAST = "Abbott Barlow Calder Dunmore Ellery Fairbank Garnet Holloway Ingram Juniper Kestrel Lowell Marlow Norwood Oakes Pemberton Quill Rowan Sterling Thorne Underhill Vance Whitlock Yarrow Ashby Birch Coyle Dorsey Easton Fenwick".split()
rng = random.Random(1231)
names = rng.sample([(f, l) for f in FIRST for l in LAST], 220)


def person(n, role, org, sid=None):
    first, last = names[n]
    mail = f"{first}.{last}@exampleville.example".lower()
    return {"sourcedId": sid or f"T{1001 + n}", "enabledUser": "true", "orgSourcedIds": org, "role": role,
            "username": mail.split("@")[0], "givenName": first, "familyName": last, "email": mail}


base, n = [], 0
for org, _, teachers in SCHOOLS:
    for role in ["administrator"] * 2 + ["teacher"] * teachers:
        base.append(person(n, role, org)); n += 1
for _ in range(2):
    base.append(person(n, "administrator", "org-district")); n += 1


def normal():
    rows = [dict(r) for r in base]
    by = {r["sourcedId"]: r for r in rows}
    teachers = lambda org: [r for r in rows if r["orgSourcedIds"] == org and r["role"] == "teacher"]
    leavers = [teachers("org-north")[3], teachers("org-river")[5], teachers("org-central")[9]]
    renamed, mailed = teachers("org-south")[:3], teachers("org-river")[1:3]
    for r, to in zip(teachers("org-north")[5:7] + teachers("org-central")[1:3], ["org-south", "org-south", "org-river", "org-river"]):
        by[r["sourcedId"]]["orgSourcedIds"] = to
    for r, last in zip(renamed, ["Hartwell", "Merriam", "Sinclair"]):
        r["familyName"] = last
    for r in mailed:
        r["email"] = r["username"] + ".t@exampleville.example"
    rows = [r for r in rows if r not in leavers]
    for i, org in enumerate(["org-north", "org-south", "org-river", "org-central", "org-central", "org-central"]):
        rows.append(person(n + i, "teacher", org))
    return rows


def write(folder, rows, orgs):
    d = OUT / folder
    d.mkdir(parents=True, exist_ok=True)
    manifest = [("manifest.version", "1.0"), ("oneroster.version", "1.1")] + [(f"file.{f}", "absent") for f in ABSENT]
    manifest += [("file.orgs", "bulk"), ("file.users", "bulk"), ("source.systemName", "Made-up district HR export")]
    for name, head, body in [("manifest.csv", ["propertyName", "value"], [dict(zip(["propertyName", "value"], m)) for m in manifest]),
                             ("orgs.csv", ORGS, orgs), ("users.csv", USERS, rows)]:
        with open(d / name, "w", newline="") as f:
            w = csv.DictWriter(f, head, restval="", lineterminator="\r\n")
            w.writeheader()
            w.writerows(body)


orgs = [{"sourcedId": "org-district", "name": "Exampleville School District", "type": "district"}] + [
    {"sourcedId": o, "name": name, "type": "school", "parentSourcedId": "org-district"} for o, name, _ in SCHOOLS]
write("baseline", base, orgs)
good = normal()
write("normal", good, orgs)
write("school-missing", [r for r in good if r["orgSourcedIds"] != "org-west"], [o for o in orgs if o["sourcedId"] != "org-west"])
renumber = [r["sourcedId"] for r in good if r["role"] == "teacher" and r["sourcedId"] in {b["sourcedId"] for b in base}]
renumber = set(random.Random(7).sample(renumber, 46))
write("ids-changed", [dict(r, sourcedId="E" + r["sourcedId"][1:] + "0") if r["sourcedId"] in renumber else r for r in good], orgs)

# Open evaluations: one teacher in four, evaluated by an administrator of the same school.
pick = random.Random(99)
admins = {o: [r for r in base if r["orgSourcedIds"] == o and r["role"] == "administrator"] for o, _, _ in SCHOOLS}
kept = {r["sourcedId"] for r in good}
teachers = [r for r in base if r["role"] == "teacher"]
chosen = pick.sample([r for r in teachers if r["sourcedId"] in kept], 33) + [next(r for r in teachers if r["sourcedId"] not in kept)]
forms = ["Classroom observation", "Mid-year review", "Year-end review"]
with open(OUT / "evaluations.csv", "w", newline="") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(["teacher", "evaluator", "form", "due"])
    for i, t in enumerate(sorted(chosen, key=lambda r: r["sourcedId"])):
        w.writerow([t["sourcedId"], admins[t["orgSourcedIds"]][i % 2]["sourcedId"], forms[i % 3], f"2027-0{1 + i % 3}-{10 + i % 18}"])
