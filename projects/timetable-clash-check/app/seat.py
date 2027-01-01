"""Seats students in classes: the most requests each, no two classes in one period, no class over its size.

A version (app/versions) says how many rounds of regrouping follow the seating and when a period counts as free.
"""

import random


class Seating:
    def __init__(self, school, version):
        self.version = version
        self.classes = {c["id"]: c for c in school["classes"]}
        self.by_course = {}
        for c in school["classes"]:
            self.by_course.setdefault(c["course"], []).append(c["id"])
        self.wants = {s["id"]: s["wants"] for s in school["students"]}
        self.has = {s: [] for s in self.wants}
        self.roll = {c: set() for c in self.classes}

    def best(self, student, keep=(), banned=None, extra=None):
        """The best set of classes for one student, trying every order; `extra` may be taken although full."""
        wants = []
        for course in self.wants[student]:
            ids = self.by_course.get(course, [])
            open_ = [i for i in ids if i != banned and (i == extra or len(self.roll[i]) - (student in self.roll[i]) < self.classes[i]["size"])]
            open_.sort(key=lambda i: (i != extra, i not in keep, len(self.roll[i]) / self.classes[i]["size"], i))
            wants.append((open_, len(ids) == 1))
        wants.sort(key=lambda w: (not any(i in keep or i == extra for i in w[0]), len(w[0])))
        top = []
        got = []

        def walk(k, taken):
            nonlocal top
            if len(got) + len(wants) - k <= len(top):
                return
            if k == len(wants):
                top = got[:]
                return
            ids, only = wants[k]
            for i in ids:
                period = self.classes[i]["period"]
                if self.version.free(taken, period, only):
                    got.append(i)
                    walk(k + 1, taken | 1 << period)
                    got.pop()
            walk(k + 1, taken)

        walk(0, 0)
        return top

    def put(self, student, ids):
        for i in self.has[student]:
            self.roll[i].discard(student)
        self.has[student] = list(ids)
        for i in ids:
            self.roll[i].add(student)

    def make_room(self, cls, moving):
        """Move one student out of a full class without costing that student a course."""
        for other in sorted(self.roll[cls]):
            if other in moving:
                continue
            had = self.has[other]
            new = self.best(other, keep=set(had) - {cls}, banned=cls)
            if self.courses_of(had) <= self.courses_of(new):
                self.put(other, new)
                return True
        return False

    def courses_of(self, ids):
        return {self.classes[i]["course"] for i in ids}

    def take(self, student, cls):
        """Seat a student in the full class `cls` if that loses them nothing and room can be made."""
        had = self.has[student]
        new = self.best(student, keep=set(had), extra=cls)
        if cls not in new or not self.courses_of(had) <= self.courses_of(new):
            return False
        before = {s: self.has[s][:] for s in self.has}
        self.put(student, new)
        for i in new:
            while len(self.roll[i]) > self.classes[i]["size"]:
                if not self.make_room(i, {student}):
                    for s, ids in before.items():
                        if self.has[s] != ids:
                            self.put(s, ids)
                    return False
        return True

    def regroup(self, rounds):
        """Unseat one short student with some classmates and seat them again; keep it only if nobody loses."""
        rng = random.Random(0)
        short = [s for s in sorted(self.wants) if len(self.has[s]) < len(self.wants[s])]
        for k in range(rounds if short else 0):
            first = short[k % len(short)]
            wanted = [i for c in self.wants[first] for i in self.by_course.get(c, [])]
            near = sorted({s for i in wanted for s in self.roll[i]} - {first})
            group = [first, *rng.sample(near, min(30, len(near)))]
            old = {s: self.has[s][:] for s in group}
            for s in group:
                self.put(s, [])
            self.put(first, self.best(first))
            fine = len(self.has[first]) > len(old[first])
            for s in group[1:] if fine else []:
                self.put(s, self.best(s, keep=set(old[s])))
                if not self.courses_of(old[s]) <= self.courses_of(self.has[s]):
                    fine = False
                    break
            if not fine:
                for s in group:
                    self.put(s, [])
                for s in group:
                    self.put(s, old[s])

    def repair(self):
        """Seat what is still missing, moving others only when they keep all their courses."""
        empty = {c: self.roll[c] for c in self.roll}
        self.roll = {c: set() for c in self.classes}
        most = {s: len(self.best(s)) for s in self.wants}
        self.roll = empty
        for _ in range(3):
            gained = False
            for student in sorted(self.wants):
                while len(self.has[student]) < most[student]:
                    n = len(self.has[student])
                    new = self.best(student, keep=set(self.has[student]))
                    if len(new) > n and self.courses_of(self.has[student]) <= self.courses_of(new):
                        self.put(student, new)
                        gained = True
                        continue
                    have = self.courses_of(self.has[student])
                    full = [i for c in self.wants[student] if c not in have for i in self.by_course.get(c, []) if len(self.roll[i]) >= self.classes[i]["size"]]
                    for cls in full:
                        if self.take(student, cls) and len(self.has[student]) > n:
                            gained = True
                            break
                    if len(self.has[student]) <= n:
                        break
            if not gained:
                return


def seat(school, version, previous=None):
    """`previous` is {student: class ids} from before a change: classes that still work are kept."""
    if previous:
        s = Seating(school, version)
        broken = []
        for student in sorted(s.wants):
            old = [i for i in previous.get(student, []) if i in s.classes]
            periods = [s.classes[i]["period"] for i in old]
            if len(old) == len(previous.get(student, [])) and len(set(periods)) == len(periods):
                s.put(student, old)
            else:
                broken.append(student)
        for student in broken:
            s.put(student, s.best(student, keep=set(previous.get(student, []))))
        s.repair()
        s.regroup(version.ROUNDS)
        return s.has
    s = Seating(school, version)
    once = {c for c, ids in s.by_course.items() if len(ids) == 1}
    for student in sorted(s.wants, key=lambda x: (-len(once.intersection(s.wants[x])), x)):
        s.put(student, s.best(student))
    s.repair()
    s.regroup(version.ROUNDS)
    return s.has
