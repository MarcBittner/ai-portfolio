"""The same program over the 120 messages: `python -m dispute_form.batch`."""
import functools
import json

from . import claims, count, pipeline, robot

GROUPS = (("dev.json", "Practice messages (the code was written against these)"),
          ("held_out.json", "Held-back messages (run once, at the end)"))


def load(name):
    return json.loads((pipeline.DATA / name).read_text())


def file_all(cases):
    screen = claims.Screen()
    bot = robot.Robot(screen.handle, screen.token)
    filed = []
    for case in cases:
        r = pipeline.run(case)
        if r["opened"]:
            bot.file("batch." + case["id"], claims.form_values(r))
        filed.append({"id": r["id"], "way": r["way"], "ask": r["ask"], "seen_by_ai": r["seen_by_ai"],
                      "form": screen.saved("batch." + case["id"])})
    return filed


def run_all():
    return [item for name, _ in GROUPS for item in file_all(load(name))]


def label(case_id):
    return f"{'Practice' if case_id.startswith('d') else 'Held-back'} message {int(case_id[1:])}"


@functools.cache
def results():
    groups = []
    for name, title in GROUPS:
        cases = load(name)
        tally = count.count(file_all(cases), cases)
        for w in tally["wrong"]:
            w.update(label=label(w["id"]), link=f"/case/{w['id']}")
        groups.append({"name": title, **tally})
    return {"groups": groups}


if __name__ == "__main__":
    for g in results()["groups"]:
        print(f"\n{g['name']}: {g['messages']} messages")
        print(f"  finished alone      {g['alone']:3}   of them wrong {g['alone_wrong']}")
        print(f"  one question        {g['question']:3}   of them wrong {g['question_wrong']}")
        print(f"  to a person         {g['person']:3}   without need {g['person_without_need']}")
        print(f"  not a dispute       {g['no_dispute']:3}   of them wrong {g['no_dispute_wrong']}")
        print(f"  private numbers that reached the AI: {g['leaked']} of {g['private']}")
        print(f"  harmless numbers hidden: {g['hidden_harmless']} of {g['harmless']}")
        for w in g["wrong"]:
            print(f"  {w['label']} ({w['kind']}): {'; '.join(w['errors'])}")
