from swapdesk.models import Case, Question


def question(new_harm=0, old_harm=0, charts=600, harmful="no", answers=()):
    """new_harm charts where only the candidate gives the harmful answer, old_harm where only the current one does."""
    safe = "yes" if harmful == "no" else "no"
    cases = [Case(id=f"n{i}", current=safe, candidate=harmful) for i in range(new_harm)]
    cases += [Case(id=f"o{i}", current=harmful, candidate=safe) for i in range(old_harm)]
    q = Question(id="q", name="Q", harmful=harmful, charts=charts, cases=cases)
    for id, a in dict(answers).items():
        next(c for c in q.cases if c.id == id).answer = a
    return q


def read(q, harmed_by_new, harmed_by_old):
    """Answers every chart: the first harmed_by_new n-charts and harmed_by_old o-charts were really harmful misses."""
    safe = "yes" if q.harmful == "no" else "no"
    for c in q.cases:
        n = int(c.id[1:])
        missed = n < (harmed_by_new if c.id[0] == "n" else harmed_by_old)
        c.answer = safe if missed else q.harmful
    return q
