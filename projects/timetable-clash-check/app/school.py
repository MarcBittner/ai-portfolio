"""Makes a made-up high school from a seed."""

import random

PERIODS = 7
FIRST = "Ada Ben Cleo Dev Elsa Finn Gia Hugo Ines Jude Kira Leo Mina Nico Opal Pax Quinn Rhea Sam Tess Uri Vera Wes Xena Yara Zane Amara Bruno Celia Dario Emil Freya".split()
TEACHERS = "Abbot Baird Castillo Dunn Ellis Fontaine Garner Hale Ibarra Joyce Kerr Lund Moreno Nash Okafor Pratt Quist Rosen Sato Tully Ubel Vance Whitaker Xu Yates Zeller Acosta Boyd Crane Doyle Eaton Frost Gibbs Hart Ivers Jarvis Kline Lowe Marsh Novak Ortiz Pace Reyes Shore Tate Vega Wynn Yost".split()

# name, department, class size, demand as a share of its pool
GRADE_ENGLISH = {9: "English 9", 10: "English 10", 11: "English 11", 12: "English 12"}
MATH = {
    9: [("Algebra 1", 75), ("Geometry", 25)],
    10: [("Geometry", 70), ("Algebra 2", 30)],
    11: [("Algebra 2", 65), ("Precalculus", 35)],
    12: [("Precalculus", 40), ("Statistics", 42), ("AP Calculus", 18)],
}
SCIENCE = {
    9: [("Biology", 85), ("Earth Science", 15)],
    10: [("Chemistry", 80), ("Earth Science", 20)],
    11: [("Chemistry", 25), ("Physics", 7), ("Environmental Science", 68)],
    12: [("Physics", 7), ("AP Biology", 16), ("Environmental Science", 77)],
}
SOCIAL = {
    9: [("World Geography", 100)],
    10: [("World History", 100)],
    11: [("US History", 100)],
    12: [("Government", 55), ("Economics", 28), ("Psychology", 17)],
}
BODY = [("PE", 60), ("Health", 25), ("Weight Training", 15)]
ELECTIVES = [
    ("Spanish 1", 16), ("Spanish 2", 15), ("Spanish 3", 7), ("French 1", 6), ("French 2", 5), ("French 3", 3),
    ("Art 1", 10), ("Ceramics", 7), ("Photography", 7), ("Digital Media", 6), ("Choir", 5), ("Orchestra", 2.4),
    ("Concert Band", 6), ("Jazz Band", 3), ("Theater", 4), ("Computer Science", 8), ("AP Computer Science", 3),
    ("Web Design", 5), ("Robotics", 4), ("Engineering", 4), ("Business", 7), ("Accounting", 4), ("Culinary Arts", 8),
    ("Woodshop", 5), ("Child Development", 4), ("Journalism", 3), ("Creative Writing", 5), ("Speech and Debate", 4),
    ("Yearbook", 3), ("Marine Science", 4), ("Sociology", 4),
]
DEPARTMENT = {
    "English": "English 9|English 10|English 11|English 12|Journalism|Creative Writing|Speech and Debate|Yearbook",
    "Math": "Algebra 1|Geometry|Algebra 2|Precalculus|Statistics|AP Calculus",
    "Science": "Biology|Earth Science|Chemistry|Physics|Environmental Science|AP Biology|Marine Science",
    "Social studies": "World Geography|World History|US History|Government|Economics|Psychology|Sociology",
    "Languages": "Spanish 1|Spanish 2|Spanish 3|French 1|French 2|French 3",
    "PE and health": "PE|Health|Weight Training",
    "Arts": "Art 1|Ceramics|Photography|Digital Media|Choir|Orchestra|Concert Band|Jazz Band|Theater",
    "Career and technical": "Computer Science|AP Computer Science|Web Design|Robotics|Engineering|Business|Accounting|Culinary Arts|Woodshop|Child Development",
}
# Shared interests: these students ask for the same rarely offered courses far more often than others.
GROUPS = [
    (0.17, "Orchestra|Concert Band", 9, {"Physics": 7}),
    (0.12, "French 3", 16, {"AP Calculus": 4, "AP Biology": 2}),
    (0.14, "AP Computer Science|Jazz Band|Robotics|Engineering", 7, {"Physics": 2}),
    (0.12, "Theater|Journalism|Choir", 7, {}),
]
# The first draft has these periods fixed before anything else is placed.
PRESET = {"Physics": 3, "Orchestra": 3, "AP Computer Science": 6, "Jazz Band": 6, "French 3": 2, "AP Calculus": 2, "Theater": 5, "Journalism": 5}
SIZE = {"PE": 36, "Weight Training": 32, "Choir": 40, "Orchestra": 36, "Concert Band": 40}
MAX_CLASSES = 5


def _pick(rng, pool, n=1):
    pool = list(pool)
    out = []
    for _ in range(n):
        name = rng.choices([p[0] for p in pool], [p[1] for p in pool])[0]
        pool = [p for p in pool if p[0] != name]
        out.append(name)
    return out


def make(seed, students=600, spare=1.0):
    rng = random.Random(seed)
    scale = students / 600
    people = []
    for i in range(students):
        grade = 9 + i % 4
        roll, likes, boost, more = rng.random(), set(), 1, {}
        for share, names, weight, extra in GROUPS:
            if roll < share:
                likes, boost, more = set(names.split("|")), weight, extra
                break
            roll -= share
        math, science = ([(n, w * more.get(n, 1)) for n, w in t[grade]] for t in (MATH, SCIENCE))
        wants = [GRADE_ENGLISH[grade], *_pick(rng, math), *_pick(rng, science), *_pick(rng, SOCIAL[grade]), *_pick(rng, BODY)]
        wants += _pick(rng, [(n, w * boost if n in likes else w) for n, w in ELECTIVES], 2)
        people.append({"id": i, "name": f"{rng.choice(FIRST)} {rng.choice('ABCDEFGHJKLMNPRSTVW')}.", "grade": grade, "wants": wants})
    demand = {}
    for p in people:
        for c in p["wants"]:
            demand[c] = demand.get(c, 0) + 1
    courses, sections = {}, {}
    for dept, names in DEPARTMENT.items():
        for name in names.split("|"):
            if name in demand:
                size = max(4, round(SIZE.get(name, 30) * min(1, scale * 1.6)))
                courses[name] = {"dept": dept, "size": size}
                sections[name] = max(1, -int(-demand[name] * spare // size))
                if name in PRESET and demand[name] <= 45:
                    sections[name] = 1
                    courses[name]["size"] = max(size, demand[name])

    teachers, names = [], iter(TEACHERS)
    for dept in DEPARTMENT:
        n = sum(sections[c] for c in courses if courses[c]["dept"] == dept)
        for _ in range(-int(-n // 4.2) if n else 0):
            teachers.append({"name": f"{'Mr.' if len(teachers) % 2 else 'Ms.'} {next(names)}", "dept": dept, "max": MAX_CLASSES})

    seats = [0] * (PERIODS + 1)
    busy = [set() for _ in teachers]
    load = [0] * len(teachers)
    classes = []
    for name in sorted(courses, key=lambda c: (sections[c] == 1, -sections[c], c)):
        dept, size = courses[name]["dept"], courses[name]["size"]
        used = []
        for k in range(sections[name]):
            mine = sorted((t for t, x in enumerate(teachers) if x["dept"] == dept), key=lambda t: (load[t], t))
            order = sorted(range(1, PERIODS + 1), key=lambda p: (used.count(p), seats[p] + rng.random() * 90, p))
            if k == 0 and sections[name] == 1 and name in PRESET:
                order.insert(0, PRESET[name])
            period, teacher = next((p, t) for p in order for t in mine if p not in busy[t] and load[t] < MAX_CLASSES)
            used.append(period)
            busy[teacher].add(period)
            load[teacher] += 1
            seats[period] += size
            classes.append({"id": f"{name} {chr(65 + k)}", "course": name, "period": period, "teacher": teacher, "size": size})
    return {"seed": seed, "periods": PERIODS, "courses": courses, "teachers": teachers, "classes": classes, "students": people}
