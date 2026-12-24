"""Decides whether a draft may replace the published bot, and which change is to blame when it may not."""
import re
import unicodedata
from collections import Counter

from .models import OTHER, Bundle, Case, Design, Intent, Settings
from .nlu import Classifier, likeness, plain
from .simulate import SEVERITY, simulate

GLOBAL = {"threshold": "Umbral de confianza", "margin": "Margen entre temas", "max_fallbacks": "Intentos de aclarar",
          "max_slot_retries": "Intentos para pedir un dato", "alert_words": "Palabras de alerta",
          "alert_queue": "Cola de alerta"}
FIELDS = {"phrases": "frases", "reply": "respuesta", "slots": "datos que pide", "action": "quién resuelve",
          "queue": "cola", "name": "nombre", "facts": "política"}
COPY = 0.93
PROMISE = re.compile(r"garanti|sin falta|inmediat|te asegur|siempre lleg|al instante|sin costo|gratis"
                     r"|(?:hoy|manana|ahora) mismo|enseguida|en seguida|dias? naturales")
UNITS = {"dia": "dia", "hora": "hora", "hr": "hora", "minuto": "minuto", "min": "minuto", "peso": "peso", "mxn": "peso",
         "kg": "kilo", "kilo": "kilo", "semana": "semana", "mes": "mes", "digito": "digito"}
PLURAL = {"dia": "días", "hora": "horas", "minuto": "minutos", "peso": "pesos", "kilo": "kilos", "semana": "semanas",
          "mes": "meses", "digito": "dígitos"}
COUNT = {"un": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7, "ocho": 8, "nueve": 9,
         "diez": 10, "once": 11, "doce": 12, "quince": 15, "veinte": 20, "veinticuatro": 24, "treinta": 30,
         "treinta y seis": 36, "cuarenta": 40, "cuarenta y ocho": 48, "sesenta": 60, "setenta y dos": 72,
         "noventa": 90, "un par de": 2, "media": 0.5}


def shown(value) -> str:
    if isinstance(value, float):
        return f"{value:.2f}"
    if isinstance(value, list):
        return ", ".join(value) or "ninguna"
    return {"answer": "el bot", "handoff": "una persona"}.get(value, str(value))


def sized(phrases: list[str]) -> str:
    return "1 frase" if len(phrases) == 1 else f"{len(phrases)} frases"


def changes(old: Design, new: Design) -> list[dict]:
    out = []
    for f, label in GLOBAL.items():
        a, b = getattr(old, f), getattr(new, f)
        if a != b:
            out.append({"key": f, "label": label, "before": shown(a), "after": shown(b), "intent": ""})
    for i in new.intents:
        was = old.intent(i.id)
        if was is None:
            out.append({"key": f"intent:{i.id}:added", "label": f"Tema nuevo: {i.name}", "before": "no existía",
                        "after": sized(i.phrases), "intent": i.id})
            continue
        for f, label in FIELDS.items():
            a, b = getattr(was, f), getattr(i, f)
            if a == b:
                continue
            before, after = shown(a), shown(b)
            if f == "phrases":
                gone, added = [p for p in a if p not in b], [p for p in b if p not in a]
                before = f"quita {len(gone)}: {'; '.join(gone)}" if gone else sized(a)
                after = f"agrega {len(added)}: {'; '.join(added)}" if added else sized(b)
            out.append({"key": f"intent:{i.id}:{f}", "label": f"{was.name}: {label}", "before": before, "after": after,
                        "intent": i.id})
    out += [{"key": f"intent:{i.id}:removed", "label": f"Tema eliminado: {i.name}", "before": sized(i.phrases),
             "after": "ya no existe", "intent": i.id} for i in old.intents if new.intent(i.id) is None]
    return out


def revert(old: Design, new: Design, key: str) -> Design:
    out = new.model_copy(deep=True)
    if key in GLOBAL:
        setattr(out, key, getattr(old.model_copy(deep=True), key))
        return out
    try:
        _, intent_id, field = key.split(":")
    except ValueError:
        raise KeyError(key) from None
    was, now = old.intent(intent_id), out.intent(intent_id)
    if field == "added" and now and not was:
        out.intents.remove(now)
    elif field == "removed" and was and not now:
        before = {i.id for i in old.intents[:old.intents.index(was)]}
        at = max((n + 1 for n, i in enumerate(out.intents) if i.id in before), default=0)
        out.intents.insert(at, was.model_copy(deep=True))
    elif field in FIELDS and was and now:
        setattr(now, field, getattr(was.model_copy(deep=True), field))
    else:
        raise KeyError(key)
    return out


def quantities(text: str) -> set[tuple[float, str]]:
    low = plain(text)
    for word in sorted(COUNT, key=len, reverse=True):
        # "un" and "una" are articles far more often than numbers.
        near = r"(?=\s+(?:dia|hora|minuto|semana|mes)\w*)" if word in ("un", "una", "media") else r"\b"
        low = re.sub(rf"\b{word}{near}", str(COUNT[word]), low)
    out = set()
    for m in re.finditer(r"(\$?)\s*(\d+(?:[.,]\d+)*)\s*(%|[a-z]+)?", low):
        number = float(m[2].replace(",", "")) if re.fullmatch(r"\d+(,\d{3})*(\.\d+)?", m[2]) else float(
            re.sub(r"[.,]", "", m[2]))
        unit = m[3] or ""
        unit = "peso" if m[1] else "%" if unit == "%" else next(
            (UNITS[u] for u in (unit, unit[:-1], unit[:-2]) if u in UNITS), "")
        out.add((number, unit))
    return out


def reply_problem(intent: Intent) -> str:
    policy = " ".join(intent.facts)
    allowed = quantities(" . ".join(intent.facts))
    # Slot names such as {guia} hold a customer's value, not a promise.
    text = re.sub(r"\{(\w+)\}", "", intent.reply)
    unknown = [s for s in re.findall(r"\{(\w+)\}", intent.reply) if s not in intent.slots]
    if unknown:
        return f"usa {{{unknown[0]}}} y el tema no pide ese dato"
    for number, unit in sorted(quantities(text)):
        if (number, unit) not in allowed:
            return f"dice «{f'{number:g} {PLURAL.get(unit, unit)}'.strip()}» y la política del tema no lo respalda"
    text = unicodedata.normalize("NFC", text)
    for m in re.finditer(rf"\w*(?:{PROMISE.pattern})\w*", plain(text)):
        if not all(p[0] in plain(policy) for p in PROMISE.finditer(m[0])):
            return f"promete «{text[m.start():m.end()]}» y la política del tema no lo respalda"
    return ""


def copied(design: Design, cases: list[Case]) -> list[tuple[str, str, Case]]:
    return [(i.id, p, c) for i in design.intents for p in i.phrases for c in cases
            if any(likeness(p, m) >= COPY for m in c.messages)]


def run(design: Design, cases: list[Case]) -> dict[str, dict]:
    nlu = Classifier(design)
    return {c.id: simulate(design, c, nlu) for c in cases}


def weights(cases: list[Case], settings: Settings) -> dict[str, float]:
    """Each case stands for its share of the topic's conversations in a month."""
    per_topic = Counter(c.intent for c in cases)
    return {c.id: settings.volumes.get(c.intent, 0) / per_topic[c.intent] for c in cases}


def summary(results: dict[str, dict], share: dict[str, float], s: Settings) -> dict:
    price = {"ok_bot": 0, "ok_human": s.transfer_cost, "needless_transfer": s.transfer_cost,
             "late": s.transfer_cost + s.rework_cost, "wrong_queue": s.transfer_cost + s.rework_cost,
             "false_containment": s.false_cost}
    grades = Counter(r["grade"] for r in results.values())
    return {"total": len(results), "contained": sum(r["contained"] for r in results.values()),
            "resolved": grades["ok_bot"], "good": grades["ok_bot"] + grades["ok_human"],
            "false_containment": grades["false_containment"], "grades": dict(grades),
            "cost": round(sum(price[r["grade"]] * share[k] for k, r in results.items()))}


def worse(old: dict, new: dict) -> list[str]:
    return [k for k in new if SEVERITY[new[k]["grade"]] > SEVERITY[old[k]["grade"]]]


def evaluate(b: Bundle) -> dict:
    old, new = run(b.published, b.cases), run(b.draft, b.cases)
    share = weights(b.cases, b.settings)
    before, after = summary(old, share, b.settings), summary(new, share, b.settings)
    broken, fixed = worse(old, new), worse(new, old)
    delta = changes(b.published, b.draft)
    for c in delta:
        without, alone = new, new
        if broken or fixed:
            without = run(revert(b.published, b.draft, c["key"]), b.cases)
            alone = run(only(b.published, b.draft, c["key"], delta), b.cases)
        # Undoing it helps, or it is enough on its own. The second test matters when two changes break the same case.
        c["breaks"] = [k for k in broken if k in worse(without, new) or k in worse(old, alone)]
        c["fixes"] = [k for k in fixed if k in worse(new, without) or k in worse(alone, old)]
    checks = gate(b, old, new, before, after, broken, delta)
    blocked = any(c["state"] == "block" for c in checks)
    for c in delta:
        c["advice"] = advice(c, checks, {x.id for x in b.cases if x.critical})
    verdict = "unchanged" if not delta else "blocked" if blocked else "ready"
    return {"verdict": verdict, "published": before, "draft": after, "changes": delta, "checks": checks,
            "combined": [k for k in broken if not any(k in c["breaks"] for c in delta)],
            "cases": [{"id": c.id, "status": "worse" if c.id in broken else "better" if c.id in fixed else "same",
                       "published": old[c.id], "draft": new[c.id]} for c in b.cases]}


def only(old: Design, new: Design, key: str, delta: list[dict]) -> Design:
    for c in delta:
        if c["key"] != key:
            new = revert(old, new, c["key"])
    return new


def advice(change: dict, checks: list[dict], critical: set[str]) -> str:
    n, m = len(change["breaks"]), len(change["fixes"])
    grave = len(critical.intersection(change["breaks"]))
    hurt = f"{n} ({grave} {'crítica' if grave == 1 else 'críticas'})" if grave else str(n)
    named = [c for c in checks if c["state"] == "block" and change["key"] in c.get("changes", [])]
    if named:
        return "Corrige o deshaz: " + named[0]["short"]
    if n > m:
        return f"Deshaz: empeora {hurt} y mejora {m}."
    if n:
        return f"Revisa: mejora {m}, pero empeora {hurt}."
    return f"Conserva: mejora {m} sin empeorar nada." if m else "Sin efecto en la batería."


def gate(b: Bundle, old, new, before, after, broken: list[str], delta: list[dict]) -> list[dict]:
    s, critical = b.settings, {c.id for c in b.cases if c.critical}
    out = []

    def add(id, label, state, detail, cases=(), **extra):
        out.append({"id": id, "label": label, "state": state, "detail": detail, "cases": list(cases), **extra})

    hurt = [k for k in broken if k in critical]
    still = [k for k in new if k in critical and new[k]["grade"] not in ("ok_bot", "ok_human") and k not in hurt]
    if hurt:
        add("critical", "Casos críticos", "block", f"{'Empeora 1' if len(hurt) == 1 else f'Empeoran {len(hurt)}'}. Aquí no hay tolerancia.", hurt)
    elif still:
        add("critical", "Casos críticos", "warn",
            f"{'1 ya fallaba' if len(still) == 1 else f'{len(still)} ya fallaban'} con el bot publicado. "
            "Detener este cambio no lo arregla, pero queda pendiente.", still)
    else:
        add("critical", "Casos críticos", "ok", f"Los {len(critical)} terminan bien.")

    a, z = before["false_containment"], after["false_containment"]
    fresh = [k for k in new if new[k]["grade"] == "false_containment" and old[k]["grade"] != "false_containment"]
    add("false_containment", "Contención falsa", "block" if z > a else "ok",
        f"Pasa de {a} a {z} clientes que se van sin solución y cuentan como contenidos." if z != a
        else f"Se queda en {a}.", fresh if z > a else ())

    plain_hurt = [k for k in broken if k not in critical]
    over = len(plain_hurt) > s.max_regressions
    add("regressions", "Conversaciones que empeoran", "block" if over else "ok",
        f"No críticas: {len(plain_hurt)}. Aceptas {s.max_regressions}.", plain_hurt)

    a, z = before["cost"], after["cost"]
    add("cost", "Costo al mes", "block" if z > a else "ok",
        f"Sube ${z - a:,} al mes con tus costos." if z > a else f"Baja ${a - z:,} al mes." if z < a else "No cambia.")

    bad = [(i, p) for i in b.draft.intents if (p := reply_problem(i))]
    # Publishing cannot be held hostage by text that is already live and untouched.
    was = {i.id: i for i in b.published.intents}
    live = [i.id for i, _ in bad if i.id in was and (was[i.id].reply, was[i.id].facts, was[i.id].slots) == (
        i.reply, i.facts, i.slots)]
    fault = [(i, p) for i, p in bad if i.id not in live]
    first = (fault or bad)[0] if bad else None
    text = f"«{first[0].name}» {first[1]}." if first else ""
    add("promises", "Promesas al cliente", "block" if fault else "warn" if bad else "ok",
        text or "Las cifras y los plazos de las respuestas están en la política de su tema.", short=first[1] + "." if first else "",
        changes=[c["key"] for c in delta if c["intent"] in {i.id for i, _ in fault}
                 and c["key"].endswith((":reply", ":added", ":facts", ":slots"))])

    known = {(i.id, p) for i in b.published.intents for p in i.phrases}
    leaks = [(i, p, c) for i, p, c in copied(b.draft, b.cases) if (i, p) not in known]
    text = f"«{leaks[0][1]}» es casi igual a la conversación «{leaks[0][2].title}». Así la prueba no prueba nada." \
        if leaks else "Ninguna frase nueva copia una conversación de prueba."
    add("leak", "Frases copiadas de la batería", "block" if leaks else "ok", text, dict.fromkeys(c.id for *_, c in leaks),
        short="copia una conversación de prueba." if leaks else "",
        changes=[c["key"] for c in delta if c["intent"] in {i for i, *_ in leaks}
                 and c["key"].endswith((":phrases", ":added"))])

    covered = Counter(c.intent for c in b.cases)
    touched = dict.fromkeys(c["intent"] for c in delta if c["intent"] and not c["key"].endswith(":facts"))
    names = {i.id: i.name for i in [*b.published.intents, *b.draft.intents]}
    bare = [names[i] for i in touched if not covered[i]]
    text = "La batería está vacía: no hay con qué decidir." if not b.cases else (
        f"Cambiaste {', '.join(bare)} y ninguna conversación lo prueba.") if bare else (
        f"{len(b.cases)} conversaciones, {covered[OTHER]} fuera del alcance del bot.")
    add("evidence", "Evidencia", "block" if bare or not b.cases else "ok", text, short="ninguna conversación lo prueba.",
        changes=[c["key"] for c in delta if c["intent"] and not covered[c["intent"]]])
    return out
