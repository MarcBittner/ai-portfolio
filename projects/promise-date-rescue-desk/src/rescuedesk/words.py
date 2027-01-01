"""Every sentence the advice uses, in English and French."""
from datetime import date

DAYS = {"en": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
        "fr": ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]}
MONTHS = {"en": ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"],
          "fr": ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]}


def day(d: date, lang: str) -> str:
    number = "1er" if lang == "fr" and d.day == 1 else d.day
    return f"{DAYS[lang][d.weekday()]} {number} {MONTHS[lang][d.month - 1]}"


def amount(n: float, lang: str) -> str:
    text = f"{n:g}"
    if lang == "fr":
        return f"{text.replace('.', ',')} jour{'s' if n >= 2 else ''}"
    return f"{text} day{'' if n == 1 else 's'}"


def percent(n: int, lang: str) -> str:
    """800 runs that all finish in time are no certainty."""
    space = " " if lang == "fr" else ""
    if n >= 100:
        return ("plus de 99" if lang == "fr" else "more than 99") + space + "%"
    if n <= 0:
        return ("moins de 1" if lang == "fr" else "less than 1") + space + "%"
    return f"{n}{space}%"


def de(name: str) -> str:
    return f"d'{name}" if name[0].lower() in "aeiouéèêh" else f"de {name}"


def move(plan, m: dict) -> dict:
    kind = m["kind"]
    if kind == "first":
        name = plan.promise(m["promise"]).name
        return {"en": f'Put all work for "{name}" first', "fr": f"Passer en premier tout le travail pour « {name} »"}
    if kind == "owner":
        i = plan.item(m["item"])
        new = i.area not in plan.person(m["to"]).knows
        return {"en": f'Give "{i.title}" to {m["to"]} instead of {i.owner}' + (f", who learns {i.area}" if new else ""),
                "fr": f"Confier « {i.title} » à {m['to']} à la place {de(i.owner)}"
                      + (f", pour apprendre le domaine « {i.area} »" if new else "")}
    if kind == "reviewer":
        i = plan.item(m["item"])
        return {"en": f'Let {m["to"]} review "{i.title}" instead of {i.reviewer}',
                "fr": f"Confier la revue de « {i.title} » à {m['to']} à la place {de(i.reviewer)}"}
    if kind == "support":
        was = next(s.person for s in plan.support if s.monday.isoformat() == m["monday"])
        d = date.fromisoformat(m["monday"])
        other = exchange_week(plan, m)
        en = f"{m['to']} takes the support week of {day(d, 'en')} from {was}"
        fr = f"{m['to']} prend la semaine de support du {day(d, 'fr')} à la place {de(was)}"
        if other:
            en += f", {was} takes the week of {day(other.monday, 'en')}"
            fr += f", et {was} prend celle du {day(other.monday, 'fr')}"
        return {"en": en, "fr": fr}
    if kind == "workaround":
        h = plan.handover(m["handover"])
        w = h.workaround
        return {"en": f'Stop waiting for {h.team}: {w.what} (adds {amount(w.days, "en")})',
                "fr": f"Ne plus attendre l'équipe {h.team} : {w.what} (ajoute {amount(w.days, 'fr')})"}
    if kind == "cut":
        i = plan.item(m["item"])
        return {"en": f'Ship "{i.title}" without {i.cut.what} (saves {amount(i.cut.days, "en")})',
                "fr": f"Livrer « {i.title} » sans {i.cut.what} (économise {amount(i.cut.days, 'fr')})"}
    if kind == "date":
        p = plan.promise(m["promise"])
        d = date.fromisoformat(m["due"])
        return {"en": f'Move the date of "{p.name}" to {day(d, "en")}',
                "fr": f"Reporter « {p.name} » au {day(d, 'fr')}"}
    if kind == "slip":
        h = plan.handover(m["handover"])
        return {"en": f'{h.team} hands over "{h.what}" {amount(m["days"], "en")} later',
                "fr": f"L'équipe {h.team} livre « {h.what} » {amount(m['days'], 'fr')} plus tard"}
    if kind == "arrived":
        h = plan.handover(m["handover"])
        return {"en": f'{h.team} has handed over "{h.what}"', "fr": f"L'équipe {h.team} a livré « {h.what} »"}
    if kind == "away":
        return {"en": f"{m['person']} is out for {amount(m['days'], 'en')} from today",
                "fr": f"{m['person']} est absent(e) pendant {amount(m['days'], 'fr')} à partir d'aujourd'hui"}
    i = plan.item(m["item"])
    return {"en": f'"{i.title}" turns out {amount(m["days"], "en")} bigger',
            "fr": f"« {i.title} » demande {amount(m['days'], 'fr')} de plus que prévu"}


def exchange_week(plan, m):
    """The next support week of the person who steps in; the other person takes it in return."""
    return next((s for s in sorted(plan.support, key=lambda s: s.monday)
                 if s.person == m["to"] and s.monday.isoformat() > m["monday"]), None)


def cause(plan, kind: str, ref=None) -> dict:
    if kind == "handover":
        h = plan.handover(ref)
        return {"en": f'Waiting for {h.team}: "{h.what}"', "if": f"If it comes on {day(h.due, 'en')} as promised",
                "fr": f"l'attente de l'équipe {h.team} (« {h.what} »)"}
    return {
        "order": {"en": "Work for other promises comes first", "if": "If this promise went first on every list",
                  "fr": "le travail pour d'autres engagements passe avant"},
        "support": {"en": "Support duty takes time from the squad", "if": "If nobody had support duty",
                    "fr": "le support prend du temps à l'équipe"},
        "size": {"en": "Work takes longer than estimated", "if": "If this work took exactly the estimate",
                 "fr": "le travail prend plus de temps qu'estimé"},
        "away": {"en": "Days away fall into this period", "if": "If nobody were away",
                 "fr": "des absences tombent dans cette période"},
        "learning": {"en": "Someone works in an area that is new to them", "if": "If everybody knew the area",
                     "fr": "une personne travaille dans un domaine nouveau pour elle"},
    }[kind]


def note(plan, r: dict) -> dict:
    p = plan.promise(r["promise"])
    safe = date.fromisoformat(r["safe_date"]) if r["safe_date"] else None
    made = [d for d in plan.decisions if not d.event]
    critical = [h for h in r["handovers"] if h["needed_by"]]
    rec, top = r["recommended"], r["causes"][0] if r["causes"] else None
    en, fr = [], []
    if r["holds"]:
        en += [f"{p.name}: {day(p.due, 'en')} holds.", "",
               f"Chance of keeping this date, by our forecast: {percent(r['chance'], 'en')}. We call a date safe from {plan.hold_at}%."]
        fr += [f"{p.name} : la date du {day(p.due, 'fr')} tient.", "",
               f"Selon notre prévision, {percent(r['chance'], 'fr')} de chances de tenir cette date. Seuil retenu : {plan.hold_at} %."]
    else:
        en += [f"{p.name}: {day(p.due, 'en')} is at risk.", "",
               f"Chance of keeping this date, by our forecast: {percent(r['chance'], 'en')}. We call a date safe from {plan.hold_at}%."]
        fr += [f"{p.name} : la date du {day(p.due, 'fr')} est menacée.", "",
               f"Selon notre prévision, {percent(r['chance'], 'fr')} de chances de tenir cette date. Seuil retenu : {plan.hold_at} %."]
        if top:
            en.append(f"Main reason: {top['en'][0].lower() + top['en'][1:]}.")
            fr.append(f"Raison principale : {top['fr']}.")
        if rec and rec["moves"][0]["kind"] != "date":
            en += ["", "A change can still save the date:"] + [f"- {t}" for t in rec["steps_en"]]
            fr += ["", "Un changement peut encore sauver la date :"] + [f"- {t}" for t in rec["steps_fr"]]
            if r["decide_by"]:
                by = date.fromisoformat(r["decide_by"])
                en.append(f"We have to decide by {day(by, 'en')}.")
                fr.append(f"Nous devons décider au plus tard le {day(by, 'fr')}.")
        if safe:
            en += ["", f"Without a change, the date we can hold is {day(safe, 'en')}."]
            fr += ["", f"Sans changement, la date que nous pouvons tenir est le {day(safe, 'fr')}."]
    if made:
        en += ["", "What we decided:"] + [f"- {d.en}" for d in made]
        fr += ["", "Ce que nous avons décidé :"] + [f"- {d.fr}" for d in made]
    if r["holds"] and critical:
        en += ["", "What it still depends on:"]
        fr += ["", "Ce dont cela dépend encore :"]
        for h in critical:
            by = date.fromisoformat(h["needed_by"])
            en.append(f'- {h["team"]}: "{h["what"]}", needed by {day(by, "en")}.')
            fr.append(f"- {h['team']} : « {h['what']} », nécessaire au plus tard le {day(by, 'fr')}.")
    return {"en": "\n".join(en), "fr": "\n".join(fr)}
