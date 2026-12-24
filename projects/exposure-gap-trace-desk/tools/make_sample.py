"""Writes the invented source files. All people, sites, IDs and readings are made up. The same rules give the same files."""
import json
from datetime import datetime, timedelta
from pathlib import Path

OUT = Path(__file__).parents[1] / "src" / "main" / "resources" / "sample"
SITES = {"HARBOR7": ("Harbor 7", 3, 24.51, 46.20), "RIDGE2": ("Ridge 2", 4.5, 33.72, 65.11), "DEPOTN": ("Depot North", 1, 44.05, 20.31)}
# feed code of the hygiene system -> site code of the personnel system
CROSSWALK = {"HBR-07": "HARBOR7", "RDG-02": "RIDGE2", "DPT-N": "DEPOTN"}
PEOPLE = [  # id, born, segments
    ("1180345561", "1984-02-11", [("HARBOR7", "2019-03-01", "2019-06-30")]),
    ("0412345678", "1988-04-12", [("HARBOR7", "2019-03-12", "2019-06-20")]),
    ("2298345678", "1988-04-12", [("RIDGE2", "2019-03-05", "2019-05-28")]),
    ("1375520914", "1990-09-30", [("RIDGE2", "2019-03-01", "2019-04-15"), ("HARBOR7", "2019-04-17", "2019-06-30")]),
    ("0093317725", "1979-12-02", [("DEPOTN", "2019-03-01", "2019-06-30")]),
    ("1466208837", "1992-07-19", [("RIDGE2", "2019-04-02", "2019-06-30")]),
    ("1590074412", "1986-01-25", [("HARBOR7", "2019-03-01", "2019-04-24")]),
    ("1622951038", "1995-11-08", [("DEPOTN", "2019-03-20", "2019-05-10")]),
    ("0745118290", "1991-05-17", [("RIDGE2", "2019-03-01", "2019-06-12")]),
    ("1709436625", "1983-08-03", [("DEPOTN", "2019-03-01", "2019-05-31")]),
]
AGENTS = {"HBR-07": ("Particulate matter PM2.5", "ug/m3", 65), "RDG-02": ("Burn pit smoke, particulate PM10", "ug/m3", 150), "DPT-N": ("Trichloroethylene in air", "ppm", 10)}


def sample(n, code, when, value, version=1, feed=None):
    name, unit, limit = AGENTS[code]
    lat, lon = SITES[CROSSWALK[code]][2:]
    return {"id": f"S-{n}", "version": version, "site": feed or code, "taken": when, "agent": name, "value": value, "unit": unit, "limit": limit,
            "lat": round(lat + (n % 7) * 0.001, 4), "lon": round(lon - (n % 5) * 0.001, 4)}


def days(start, count, step, hour):
    t = datetime.fromisoformat(start)
    return [(t + timedelta(days=i * step)).strftime(f"%Y-%m-%dT{hour}:00Z") for i in range(count)]


batches = []


def batch(name, sent, items):
    batches.append({"batch": name, "sent": sent, "count": len(items), "samples": items})


batch("IH-2201", "2019-03-20T05:00:00Z", [
    *[sample(1001 + i, "HBR-07", t, 48 + i * 9) for i, t in enumerate(days("2019-03-04", 3, 3, "09:30"))],
    sample(1004, "HBR-07", "2019-03-11T21:40:00Z", 212),                                  # 00:40 on March 12 at the site: an arrival day
    *[sample(1005 + i, "RDG-02", t, 96 + i * 31) for i, t in enumerate(days("2019-03-03", 4, 4, "07:15"))],
    *[sample(1009 + i, "DPT-N", t, 3 + i) for i, t in enumerate(days("2019-03-06", 3, 5, "10:00"))]])
batch("IH-2202", "2019-04-18T05:00:00Z", [
    sample(1012, "RDG-02", "2019-04-01T19:45:00Z", 188),                                  # 00:15 on April 2 at the site: an arrival day
    sample(1013, "RDG-02", "2019-04-09T07:15:00Z", 41, 2),                                # the lab's correction arrives before the first report
    *[sample(1014 + i, "DPT-N", t, 6 + i * 3) for i, t in enumerate(days("2019-04-02", 3, 6, "10:00"))]])
batch("IH-2203", "2019-04-30T05:00:00Z", [                                                 # too long for the gateway
    *[sample(1020 + i, "HBR-07", t, 58 + (i * 23) % 90) for i, t in enumerate(days("2019-04-02", 9, 2, "09:30"))],
    *[sample(1029 + i, "RDG-02", t, 120 + (i * 37) % 95) for i, t in enumerate(days("2019-04-04", 6, 2, "07:15"))],
    sample(1035, "HBR-07", "2019-04-24T22:10:00Z", 301),                                  # 01:10 on April 25: one person left on April 24
    sample(1036, "HBR-07", "2019-04-26T09:30:00Z", 240), sample(1037, "HBR-07", "2019-04-28T09:30:00Z", 266)])
batch("IH-2204", "2019-05-02T05:00:00Z", [
    sample(1013, "RDG-02", "2019-04-09T07:15:00Z", 410, 1),
    *[sample(1040 + i, "DPT-N", t, 4 + i * 4) for i, t in enumerate(days("2019-04-20", 4, 5, "10:00"))]])
batch("IH-2205", "2019-06-03T05:00:00Z", [
    *[sample(1050 + i, "HBR-07", t, 71 + i * 44, feed="HBR-07N") for i, t in enumerate(days("2019-05-14", 4, 4, "09:30"))],
    *[sample(1054 + i, "RDG-02", t, 88 + i * 29) for i, t in enumerate(days("2019-05-08", 4, 5, "07:15"))],
    sample(1058, "RDG-02", "2019-05-28T20:05:00Z", 233)])                                 # 00:35 on May 29: one person left on May 28


def hl7(n, person, born, when, code, name, value, unit, limit):
    flag = "H" if value > limit else "N"
    return "\n".join([
        f"MSH|^~\\&|CLINLAB|FAC{n % 3 + 1}|EXPREC|HUB|{when}+0000||ORU^R01^ORU_R01|LAB-{n}|P|2.5.1",
        f"PID|1||{person}^^^PERSONNEL^NI||INVENTED^PERSON||{born.replace('-', '')}|U",
        f"OBR|1||LAB-{n}|{code}^{name}^LN|||{when}+0000",
        f"OBX|1|NM|{code}^{name}^LN||{value}|{unit}|0-{limit}|{flag}|||F"])


LEAD, TCA = ("5671-3", "Lead in blood", "ug/dL", 5), ("2986-8", "Trichloroacetic acid in urine", "mg/L", 15)
results = []
for n, person, when, test, value in [
    (7001, 0, "20190415083000", LEAD, 3.1), (7002, 1, "20190416083000", LEAD, 9.4), (7003, 2, "20190417083000", LEAD, 2.2),
    (7004, 4, "20190502090000", TCA, 22), (7005, 7, "20190503090000", TCA, 11), (7006, 8, "20190520083000", LEAD, 6.8),
    (7007, 9, "20190521090000", TCA, 17), (7008, 1, "20190612083000", LEAD, 7.7), (7009, 5, "20190614083000", LEAD, 1.9)]:
    code, name, unit, limit = test
    results.append(hl7(n, PEOPLE[person][0], PEOPLE[person][1], when, code, name, value, unit, limit))

segments, n = [], 1
for person, born, stays in PEOPLE:
    for site, start, end in stays:
        segments.append(f'  <segment id="SEG-{n}" person="{person}" born="{born}" site="{site}" from="{start}" to="{end}"/>')
        n += 1
OUT.mkdir(parents=True, exist_ok=True)
(OUT / "personnel.xml").write_text(f'<personnel batch="PER-0311" count="{len(segments)}">\n' + "\n".join(segments) + "\n</personnel>\n")
text = ",\n".join("  " + json.dumps({k: v for k, v in b.items() if k != "samples"})[:-1] + ', "samples": [\n'
                  + ",\n".join("    " + json.dumps(s) for s in b["samples"]) + "]}" for b in batches)
(OUT / "samples.json").write_text("[\n" + text + "\n]\n")
(OUT / "results.hl7").write_text("\n\n".join(results) + "\n")
(OUT / "sites.csv").write_text("site,name,utc_offset,lat,lon\n" + "".join(
    f"{c},{n},{'+' if o >= 0 else '-'}{int(o):02}:{int(o % 1 * 60):02},{a},{b}\n" for c, (n, o, a, b) in SITES.items()))
(OUT / "crosswalk.csv").write_text("feed_code,site\n" + "".join(f"{a},{b}\n" for a, b in CROSSWALK.items()))
