"""The message to the contributor. Code writes it; a model may reword it; code checks the rewording."""
import os
import re
from collections import OrderedDict
from collections.abc import Awaitable, Callable
from datetime import date
from typing import Annotated, Literal

import httpx
from pydantic import BaseModel, ConfigDict, Field, model_validator

Lang = Literal["en", "es", "de"]
Direction = Literal["left", "right", "up", "down"]


class Ask(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["selfie", "turn", "original", "old"]
    no: Annotated[int, Field(ge=1, le=999)] | None = None
    dirs: Annotated[list[Direction], Field(max_length=4)] = []
    before: date | None = None
    after: date | None = None
    apart: bool = False

    @model_validator(mode="after")
    def whole(self):
        if self.kind == "original" and self.no is None:
            raise ValueError("an original needs its photo number")
        if self.kind == "turn" and not self.dirs:
            raise ValueError("a head turn needs a direction")
        return self


class Facts(BaseModel):
    """No names, no free text and no picture: the server never learns who or what is on a photo."""

    model_config = ConfigDict(extra="forbid")
    lang: Lang
    state: Literal["pay", "ask", "close"]
    photos: Annotated[int, Field(ge=0, le=999)]
    asks: Annotated[list[Ask], Field(max_length=60)] = []
    first: date
    last: date
    gap_months: Annotated[int, Field(ge=1, le=240)]
    open_from: date | None = None

    @model_validator(mode="after")
    def whole(self):
        if self.state == "ask" and not self.asks:
            raise ValueError("nothing to ask for")
        if self.state == "close" and self.open_from is None:
            raise ValueError("a closed set needs the day from which it can be sent again")
        return self


MONTHS = {
    "en": ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"],
    "es": ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"],
    "de": ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"],
}
WAYS = {
    "en": {"left": "to your left", "right": "to your right", "up": "up", "down": "down"},
    "es": {"left": "a tu izquierda", "right": "a tu derecha", "up": "hacia arriba", "down": "hacia abajo"},
    "de": {"left": "nach links", "right": "nach rechts", "up": "nach oben", "down": "nach unten"},
}
OR = {"en": " or ", "es": " o ", "de": " oder "}
T = {
    "en": {
        "hello": "Hello, thank you for your photos.",
        "pay": "Your set is complete. We accept {n} of your photos.",
        "pay1": "Your set is complete. We accept 1 of your photos.",
        "ask": "Your set is not complete yet. Please send:",
        "close": "We cannot complete your set yet. We only use photos that show you as an adult, and the old photos must "
                 "be at least {gap} months apart. You can send a new set from {day}. We delete the photos we cannot use.",
        "selfie1": "1 new selfie, taken on the day you send it. Look straight into the camera.",
        "selfie": "{n} new selfies, taken on the day you send them. Look straight into the camera.",
        "turn1": "1 new selfie with your head turned {ways}.",
        "turn": "{n} new selfies with your head turned a different way in each: {ways}.",
        "original": "Photo {no}: the original file from the phone or camera that took it, not a copy from a chat app and "
                    "not a picture of a print. We need the date the camera saved.",
        "else": "If you do not have it, send another photo of you, taken {when}.",
        "old1": "1 old photo of you, taken {when}. Send the original file.",
        "old": "{n} old photos of you, taken {when}. Send the original files.",
        "apart": "{n} old photos of you, taken {when}, with at least {gap} months between them. Send the original files.",
        "before": "on or before {d}", "after": "on or after {d}", "between": "from {a} to {b}",
        "bye": "Your other photos can stay as they are.",
    },
    "es": {
        "hello": "Hola, gracias por tus fotos.",
        "pay": "Tu envío está completo. Aceptamos {n} de tus fotos.",
        "pay1": "Tu envío está completo. Aceptamos 1 de tus fotos.",
        "ask": "Tu envío todavía no está completo. Por favor, envía:",
        "close": "Todavía no podemos completar tu envío. Solo usamos fotos en las que ya eres mayor de edad, y entre las "
                 "fotos antiguas debe haber al menos {gap} meses. Puedes hacer un nuevo envío a partir del {day}. "
                 "Borramos las fotos que no podemos usar.",
        "selfie1": "1 selfie nueva, hecha el mismo día en que la envías. Mira de frente a la cámara.",
        "selfie": "{n} selfies nuevas, hechas el mismo día en que las envías. Mira de frente a la cámara.",
        "turn1": "1 selfie nueva con la cabeza girada {ways}.",
        "turn": "{n} selfies nuevas, cada una con la cabeza girada en una dirección distinta: {ways}.",
        "original": "Foto {no}: el archivo original del teléfono o la cámara que la hizo, no una copia de una app de chat "
                    "ni una foto de una foto en papel. Necesitamos la fecha que guardó la cámara.",
        "else": "Si no lo tienes, envía otra foto tuya, hecha {when}.",
        "old1": "1 foto antigua tuya, hecha {when}. Envía el archivo original.",
        "old": "{n} fotos antiguas tuyas, hechas {when}. Envía los archivos originales.",
        "apart": "{n} fotos antiguas tuyas, hechas {when}, con al menos {gap} meses entre ellas. "
                 "Envía los archivos originales.",
        "before": "el {d} o antes", "after": "el {d} o después", "between": "entre el {a} y el {b}",
        "bye": "Tus otras fotos pueden quedarse como están.",
    },
    "de": {
        "hello": "Hallo, danke für deine Fotos.",
        "pay": "Deine Sendung ist vollständig. Wir nehmen {n} deiner Fotos an.",
        "pay1": "Deine Sendung ist vollständig. Wir nehmen 1 deiner Fotos an.",
        "ask": "Deine Sendung ist noch nicht vollständig. Bitte schicke uns noch:",
        "close": "Wir können deine Sendung noch nicht abschließen. Wir verwenden nur Fotos, auf denen du schon volljährig "
                 "bist, und zwischen den alten Fotos müssen mindestens {gap} Monate liegen. Ab dem {day} kannst du neue "
                 "Fotos schicken. Fotos, die wir nicht verwenden können, löschen wir.",
        "selfie1": "1 neues Selfie, aufgenommen an dem Tag, an dem du es schickst. Schau gerade in die Kamera.",
        "selfie": "{n} neue Selfies, aufgenommen an dem Tag, an dem du sie schickst. Schau gerade in die Kamera.",
        "turn1": "1 neues Selfie, auf dem du den Kopf {ways} drehst.",
        "turn": "{n} neue Selfies, auf denen du den Kopf jedes Mal in eine andere Richtung drehst: {ways}.",
        "original": "Foto {no}: die Originaldatei von dem Handy oder der Kamera, mit der es gemacht wurde, keine Kopie aus "
                    "einer Chat-App und kein Foto von einem Abzug. Wir brauchen das Datum, das die Kamera gespeichert hat.",
        "else": "Wenn du sie nicht hast, schicke ein anderes Foto von dir, aufgenommen {when}.",
        "old1": "1 altes Foto von dir, aufgenommen {when}. Schicke die Originaldatei.",
        "old": "{n} alte Fotos von dir, aufgenommen {when}. Schicke die Originaldateien.",
        "apart": "{n} alte Fotos von dir, aufgenommen {when}, mit mindestens {gap} Monaten dazwischen. "
                 "Schicke die Originaldateien.",
        "before": "am {d} oder davor", "after": "am {d} oder danach", "between": "zwischen dem {a} und dem {b}",
        "bye": "Deine anderen Fotos können so bleiben.",
    },
}


def day_text(d: date, lang: str) -> str:
    month = MONTHS[lang][d.month - 1]
    return {"en": f"{d.day} {month} {d.year}", "es": f"{d.day} de {month} de {d.year}", "de": f"{d.day}. {month} {d.year}"}[lang]


def fixed_text(f: Facts) -> str:
    t, lang = T[f.lang], f.lang

    def line(key: str, n: int, **kw) -> str:
        return t[key + "1" if n == 1 else key].format(n=n, **kw)

    if f.state == "pay":
        return f"{t['hello']}\n\n{line('pay', f.photos)}"
    if f.state == "close":
        return f"{t['hello']}\n\n{t['close'].format(gap=f.gap_months, day=day_text(f.open_from, lang))}"

    def when(a: Ask) -> str:
        parts = [t[k].format(d=day_text(v, lang)) for k, v in (("before", a.before), ("after", a.after)) if v]
        return OR[lang].join(parts) or t["between"].format(a=day_text(f.first, lang), b=day_text(f.last, lang))

    lines = []
    if n := sum(a.kind == "selfie" for a in f.asks):
        lines.append(line("selfie", n))
    if turns := [a for a in f.asks if a.kind == "turn"]:
        ways = [WAYS[lang][d] for d in dict.fromkeys(turns[0].dirs)]
        joined = ", ".join(ways[:-1]) + (OR[lang] if len(ways) > 1 else "") + ways[-1]
        lines.append(line("turn", len(turns), ways=joined))
    for a in f.asks:
        if a.kind == "original":
            lines.append(f"{t['original'].format(no=a.no)} {t['else'].format(when=when(a))}")
    olds = [a for a in f.asks if a.kind == "old"]
    if apart := [a for a in olds if a.apart]:
        lines.append(t["apart"].format(n=len(apart), when=when(apart[0]), gap=f.gap_months))
    for a in olds:
        if a.before or a.after:
            lines.append(line("old", 1, when=when(a)))
    if n := sum(not (a.apart or a.before or a.after) for a in olds):
        lines.append(line("old", n, when=when(Ask(kind="old"))))
    numbered = "\n".join(f"{i}. {x}" for i, x in enumerate(lines, 1))
    return f"{t['hello']}\n{t['ask']}\n\n{numbered}" + (f"\n\n{t['bye']}" if f.photos else "")


COMMON = {"en": {"the", "you", "your", "of", "please", "we"}, "es": {"de", "tu", "tus", "el", "la", "por", "una", "fotos"},
          "de": {"du", "dein", "deine", "der", "die", "das", "bitte", "von", "wir"}}
MONEY = re.compile(r"[$€£%]|\b(usd|eur|dollars?|euros?|dólares|bonus|bono|pay\w*|paid|money|geld|dinero|pag\w+|bezahl\w*)\b", re.IGNORECASE)


def fault(draft: str, fixed: str, f: Facts) -> str | None:
    """Why this rewording must not be sent, or None."""
    low = " ".join(draft.lower().split())
    if not 40 <= len(draft) <= len(fixed) * 2 + 200:
        return "it is too short or too long"
    known = [f.first, f.last, f.open_from, *(d for a in f.asks for d in (a.before, a.after))]
    dates = [day_text(d, f.lang).lower() for d in known if d]
    if missing := [d for d in dates if d in fixed.lower() and d not in low]:
        return f"it lost the date {missing[0]}"
    for a in f.asks:
        if a.kind == "original" and not re.search(rf"\bfotos? {a.no}\b|\bphotos? {a.no}\b", low):
            return f"it lost photo {a.no}"
        if a.kind == "turn" and (lost := [d for d in a.dirs if WAYS[f.lang][d].split()[-1] not in low]):
            return f"it lost the direction {lost[0]}"
    allowed = set(re.findall(r"\d+", fixed))
    # "1 new selfie" may become "a new selfie"; the numbers of the list itself may go.
    counts = re.findall(r"\d+", re.sub(r"^\d+\. ", "", fixed, flags=re.MULTILINE))
    if gone := [n for n in counts if n != "1" and n not in re.findall(r"\d+", draft)]:
        return f"it lost the number {gone[0]}"
    if extra := [n for n in re.findall(r"\d+", draft) if n not in allowed]:
        return f"it brought in the number {extra[0]}"
    if MONEY.search(draft):
        return "it speaks about money"
    if re.search(r"https?:|www\.|@", low):
        return "it holds a link or an address"
    words = set(re.findall(r"[a-zäöüßáéíóúñ]+", low))
    hits = {k: len(words & v) for k, v in COMMON.items()}
    if hits[f.lang] < 2 or hits[f.lang] < max(hits.values()):
        return "it is not in the contributor's language"
    return None


SYSTEM = (
    "You reword a short message to a person who sends photos to a data project. Keep the language. Use short, friendly, "
    "plain words that somebody with little schooling understands. Keep every numbered request, every photo number, every "
    "direction and every date exactly as written. Add no request, number, promise, link or word about money. "
    "Answer with the message only."
)


async def gateway(fixed: str) -> tuple[str, str]:
    headers = {"user-agent": "selfie-set-repair-desk"}
    if key := os.environ.get("LLM_API_KEY"):
        headers["authorization"] = f"Bearer {key}"
    body = {"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": fixed}], "max_tokens": 700}
    if model := os.environ.get("LLM_MODEL"):
        body["model"] = model
    async with httpx.AsyncClient(timeout=httpx.Timeout(20, connect=4)) as c:
        r = await c.post(os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions", json=body, headers=headers)
    r.raise_for_status()
    d = r.json()
    if d.get("x_tier") == "offline":
        raise ValueError("no model behind the gateway")
    text = d["choices"][0]["message"]["content"]
    if not isinstance(text, str):
        raise TypeError("no text")
    return text.strip(), str(d.get("x_label") or d.get("model") or "language model")[:60]


Chat = Callable[[str], Awaitable[tuple[str, str]]]
_kept: OrderedDict[str, dict] = OrderedDict()


async def write(f: Facts, chat: Chat = gateway) -> dict:
    fixed = fixed_text(f)
    if chat is gateway and not os.environ.get("LLM_GATEWAY_URL"):
        return {"text": fixed, "source": "rules", "note": "Fixed text. No model is connected."}
    if fixed in _kept:
        return _kept[fixed]
    try:
        draft, label = await chat(fixed)
    except (httpx.HTTPError, httpx.InvalidURL, KeyError, IndexError, TypeError, ValueError, AttributeError):
        return {"text": fixed, "source": "rules", "note": "Fixed text. The model did not answer."}
    if why := fault(draft, fixed, f):
        return {"text": fixed, "source": "rules", "note": f"Fixed text. The model's version was refused: {why}."}
    out = {"text": draft, "source": "model",
           "note": f"Worded by {label}. Code checked its dates, photo numbers, directions and language."}
    _kept[fixed] = out
    if len(_kept) > 200:
        _kept.popitem(last=False)
    return out
