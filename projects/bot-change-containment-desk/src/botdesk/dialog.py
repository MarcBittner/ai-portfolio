"""The bot itself: one message in, one decision out, with the reason."""
import re
from collections.abc import Iterable

from .models import GENERAL, Design
from .nlu import Classifier, plain, words

SLOT = {"guia": "el número de guía (12 dígitos)", "cp_origen": "el código postal de origen",
        "cp_destino": "el código postal de destino", "peso": "el peso en kilos"}
NOTE = {"guia": "guía {}", "cp_origen": "origen {}", "cp_destino": "destino {}", "peso": "{} kilos"}
WEIGHT = re.compile(r"(\d+(?:[.,]\d+)?)\s*(?:kg|kgs|kilo|kilos)\b")

DATUM = r"(?:dato|numero|guia|codigo|cp|peso)"
REFUSAL = re.compile(rf"\bno (?:lo|la|los|las) (?:tengo|encuentro|recuerdo|conozco|se)\b"
                     rf"|\bno (?:tengo|encuentro|recuerdo|conozco|se) (?:cual es )?(?:(?:ese|esa|el|la|mi) )?{DATUM}\b")


def numbers(text: str) -> list[str]:
    """Digit runs, joining the spaces and hyphens people type inside a tracking number."""
    clean = WEIGHT.sub(" ", plain(text))
    joined = re.sub(r"(?<=\d)[ -](?=\d)", "", clean)
    runs = re.findall(r"\d+", joined)
    if any(len(r) == 12 for r in runs):
        return runs
    return re.findall(r"\d+", clean) if re.search(r"\b\d{5}\b", clean) else runs


def extract(text: str, awaiting: str = "") -> dict[str, str]:
    found = {}
    if m := WEIGHT.search(plain(text)):
        found["peso"] = m[1].replace(",", ".")
    runs = numbers(text)
    if guia := next((r for r in runs if len(r) == 12), None):
        found["guia"] = guia
    codes = [r for r in runs if len(r) == 5]
    if len(codes) >= 2:
        found["cp_origen"], found["cp_destino"] = codes[:2]
    elif codes:
        found[awaiting if awaiting.startswith("cp_") else "cp_origen"] = codes[0]
    if awaiting == "peso" and "peso" not in found and (m := re.fullmatch(r"\s*(\d{1,3}(?:[.,]\d+)?)\s*", text)):
        found["peso"] = m[1].replace(",", ".")
    return found


def alert(design: Design, text: str) -> str:
    padded = f" {' '.join(re.findall(r'[a-z0-9]+', plain(text)))} "
    for word in design.alert_words:
        key = " ".join(re.findall(r"[a-z0-9]+", plain(word)))
        if key and any(f" {key}{end} " in padded for end in ("", "s", "es")):
            return word
    return ""


class Session:
    def __init__(self, design: Design, classifier: Classifier | None = None):
        self.design = design
        self.nlu = classifier or Classifier(design)
        self.data: dict[str, str] = {}
        self.intent = ""
        self.awaiting = ""
        self.options: list[str] = []
        self.fallbacks = self.retries = 0
        self.answered: set[str] = set()
        self.closed = False

    def step(self, text: str) -> dict:
        self.scores: list[dict] = []
        result = self._decide(text)
        result = {"user": text, "intent": self.intent, "queue": "", "options": [], "data": dict(self.data), "slot": self.awaiting,
                  "scores": self.scores[:3], **result}
        self.closed = result["kind"] == "handoff"
        return result

    def _handoff(self, queue: str, why: str) -> dict:
        have = ", ".join(NOTE[k].format(v) for k, v in self.data.items())
        note = f" Le paso lo que ya me diste ({have}) para que no lo repitas." if have else ""
        return {"kind": "handoff", "queue": queue, "why": why, "reply": f"Te comunico con {queue}.{note}"}

    def _decide(self, text: str) -> dict:
        if word := alert(self.design, text):
            return self._handoff(self.design.alert_queue, f"Dijo «{word}», que es palabra de alerta.")
        found = extract(text, self.awaiting)
        self.data.update(found)
        self.scores = self.nlu.rank(text)
        top = self.scores[0]
        if self.options:
            picked = self._pick(text)
            self.options = []
            if picked:
                self.intent = picked
                return self._act("Eligió una de las opciones.")
        if self.awaiting:
            if self.awaiting in found:
                self.awaiting = ""
                return self._act("Dio el dato que faltaba.")
            if REFUSAL.search(plain(text)):
                return self._slot_handoff(f"El cliente no tiene {SLOT[self.awaiting]}.")
            changed_topic = top["intent"] != self.intent and top["score"] >= self.design.threshold
            if not changed_topic:
                return self._retry(text)
            self.awaiting = ""
        return self._classify(top)

    def _pick(self, text: str) -> str:
        said = set(words(text))
        for n, mark in enumerate(({"primera", "primero", "uno"}, {"segunda", "segundo", "dos"})):
            if said & mark or text.strip() == str(n + 1):
                return self.options[n]
        for option in self.options:
            if plain(self.design.intent(option).name) in plain(text):
                return option
        return ""

    def _slot_handoff(self, why: str) -> dict:
        intent = self.design.intent(self.intent)
        return self._handoff(intent.queue if intent.action == "handoff" else GENERAL, why)

    def _retry(self, text: str) -> dict:
        self.retries += 1
        if self.retries > self.design.max_slot_retries:
            return self._slot_handoff(f"No se obtuvo {SLOT[self.awaiting]} en {self.retries} intentos.")
        digits = max((len(r) for r in numbers(text)), default=0)
        size = {"guia": 12, "cp_origen": 5, "cp_destino": 5}.get(self.awaiting)
        hint = f"Conté {digits} dígitos y deben ser {size}. " if digits and size else ""
        return {"kind": "slot_retry", "why": f"El mensaje no trae {SLOT[self.awaiting]}.",
                "reply": f"{hint}¿Me compartes {SLOT[self.awaiting]}? Si no lo tienes, dime «no lo tengo»."}

    def _classify(self, top: dict) -> dict:
        d, second = self.design, self.scores[1] if len(self.scores) > 1 else None
        if top["score"] < d.threshold:
            self.fallbacks += 1
            why = f"La mejor coincidencia llega a {top['score']:.2f} y el umbral es {d.threshold:.2f}."
            if self.fallbacks > d.max_fallbacks:
                return self._handoff(GENERAL, f"{why} Se agotaron los intentos de aclarar ({d.max_fallbacks}).")
            menu = ", ".join(i.name.lower() for i in d.intents[:4])
            reply = ("No te entendí bien. ¿Me lo cuentas con otras palabras?" if self.fallbacks == 1
                     else f"Sigo sin entender. Puedo ayudarte con: {menu}. ¿Qué necesitas?")
            return {"kind": "fallback", "intent": "", "why": why, "reply": reply}
        self.fallbacks = 0
        gap = top["score"] - second["score"] if second else 1.0
        if gap < d.margin:
            self.options = [top["intent"], second["intent"]]
            names = [d.intent(o).name for o in self.options]
            return {"kind": "clarify", "intent": "", "options": list(self.options),
                    "why": f"Dos temas quedan a {gap:.2f} y el margen pide {d.margin:.2f}.",
                    "reply": f"¿Qué necesitas? 1) {names[0]} 2) {names[1]}"}
        self.intent = top["intent"]
        return self._act(f"Se parece {top['score']:.2f} a «{top['phrase']}» (umbral {d.threshold:.2f}).")

    def _act(self, why: str) -> dict:
        intent = self.design.intent(self.intent)
        missing = next((s for s in intent.slots if s not in self.data), "")
        if missing:
            self.awaiting, self.retries = missing, 0
            return {"kind": "ask_slot", "why": why, "reply": f"{intent.name}: ¿me compartes {SLOT[missing]}?"}
        if intent.action == "handoff":
            return self._handoff(intent.queue, f"{why} Este tema lo resuelve una persona.")
        if intent.id in self.answered:
            return self._handoff(GENERAL, "Ya se le respondió esto y volvió a preguntar: la respuesta no le sirvió.")
        self.answered.add(intent.id)
        reply = intent.reply
        for slot, value in self.data.items():
            reply = reply.replace("{" + slot + "}", value)
        return {"kind": "answer", "why": why, "reply": reply}


def talk(design: Design, messages: Iterable[str], classifier: Classifier | None = None) -> list[dict]:
    session, steps = Session(design, classifier), []
    for m in messages:
        steps.append(session.step(m))
        if session.closed:
            break
    return steps
