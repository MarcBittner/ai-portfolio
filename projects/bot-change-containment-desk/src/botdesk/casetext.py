"""Reads audited conversations from pasted text and writes them back in the same format."""
import re

from .models import GENERAL, OTHER, Case, Design
from .nlu import plain

DATA = {"guia": "guia", "cp origen": "cp_origen", "cp destino": "cp_destino", "peso": "peso"}
LABEL = {v: k for k, v in DATA.items()}
HINT = "Usa «Cliente:», «Bot:», «Esperado:», «Cola:», «Límite:», «Crítico:» o un dato como «Guía:»."


class BadText(ValueError):
    pass


def mask(text: str) -> str:
    text = re.sub(r"\S+@\S+\.\w+", "[correo]", text)
    # Ten digits is a phone; a tracking number has twelve.
    return re.sub(r"(?<!\d)(?:\+?52[ -]?)?\d{2,3}[ -]?\d{3,4}[ -]?\d{4}(?!\d)",
                  lambda m: "[teléfono]" if len(re.sub(r"\D", "", m[0].removeprefix("+52"))) == 10 else m[0], text)


def find_intent(name: str, design: Design, line: int) -> str:
    want = plain(name).strip()
    if want in (OTHER, "otro tema", "fuera de alcance"):
        return OTHER
    for i in design.intents:
        if want in (i.id, plain(i.name)):
            return i.id
    raise BadText(f"Línea {line}: el tema «{name.strip()}» no existe en el borrador. Usa su nombre o «{OTHER}».")


def parse(text: str, design: Design, taken: set[str]) -> list[Case]:
    cases, block, start = [], [], 0
    for n, raw in enumerate([*text.splitlines(), ""], 1):
        if raw.strip():
            start = start or n
            block.append((n, raw.strip()))
        elif block:
            cases.append(one(block, start, design, taken))
            taken.add(cases[-1].id)
            block, start = [], 0
    if not cases:
        raise BadText("No hay ninguna conversación en el texto.")
    return cases


def one(block: list[tuple[int, str]], start: int, design: Design, taken: set[str]) -> Case:
    title, messages, data, intent, outcome, queue, turns, critical = "", [], {}, "", "", "", 3, False
    for n, line in block:
        if line.startswith("#"):
            title = mask(line.lstrip("# "))[:120]
            continue
        head, colon, value = line.partition(":")
        key, value = plain(head).strip(), value.strip()
        if not colon or not value:
            raise BadText(f"Línea {n}: no entiendo «{line[:60]}». {HINT}")
        if key == "cliente":
            messages.append(mask(value))
        elif key == "bot":
            continue
        elif key in DATA:
            data.setdefault(DATA[key], []).append(value)
        elif key == "esperado":
            name, _, who = value.rpartition("/")
            outcome = {"bot": "bot", "persona": "human", "humano": "human"}.get(plain(who).strip(), "")
            if not outcome or not name:
                raise BadText(f"Línea {n}: escribe «Esperado: tema / bot» o «Esperado: tema / persona».")
            intent = find_intent(name, design, n)
        elif key == "cola":
            queue = value
        elif key == "limite":
            if not value.isdigit() or not 1 <= int(value) <= 12:
                raise BadText(f"Línea {n}: el límite es un número de mensajes de 1 a 12.")
            turns = int(value)
        elif key == "critico":
            critical = plain(value) in ("si", "x", "1")
        else:
            raise BadText(f"Línea {n}: no conozco «{head.strip()[:40]}». {HINT}")
    if not messages:
        raise BadText(f"Línea {start}: la conversación no tiene ningún «Cliente:».")
    if not outcome:
        raise BadText(f"Línea {start}: falta «Esperado: tema / bot» o «Esperado: tema / persona».")
    if intent == OTHER and outcome == "bot":
        raise BadText(f"Línea {start}: lo que queda fuera del alcance solo puede esperar a una persona.")
    topic = design.intent(intent)
    if outcome == "human" and not queue:
        queue = topic.queue if topic else GENERAL
    number = len(taken) + 1
    while f"c{number:02}" in taken:
        number += 1
    try:
        return Case(id=f"c{number:02}", title=title or messages[0][:80], messages=messages, data=data, intent=intent,
                    outcome=outcome, queue=queue if outcome == "human" else "", max_turns=turns, critical=critical)
    except ValueError as e:
        raise BadText(f"Línea {start}: la conversación tiene demasiados mensajes o un texto muy largo.") from e


def write(cases: list[Case], design: Design) -> str:
    out = []
    for c in cases:
        topic = design.intent(c.intent)
        who = "bot" if c.outcome == "bot" else "persona"
        lines = [f"# {c.title}", *(f"Cliente: {m}" for m in c.messages)]
        lines += [f"{LABEL[k].capitalize()}: {v}" for k, vs in c.data.items() for v in vs]
        lines.append(f"Esperado: {topic.name if topic else OTHER} / {who}")
        if c.outcome == "human":
            lines += [f"Cola: {c.queue}", f"Límite: {c.max_turns}"]
        if c.critical:
            lines.append("Crítico: sí")
        out.append("\n".join(lines))
    return "\n\n".join(out) + "\n"
