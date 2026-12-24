"""New example phrases for a topic. A model or a glossary proposes; the battery decides."""
import re

from .ai import Unavailable, ask
from .gate import COPY, SEVERITY, run
from .models import Case, Design, Intent
from .nlu import STOP, likeness, plain, words

SYSTEM = """Eres diseñador conversacional de un bot de envíos para vendedores en México.
Escribe 6 frases nuevas con las que un cliente real pediría el tema indicado, por chat, en español de México.
De 3 a 12 palabras cada una. Usa palabras distintas a las frases actuales. Sin números, nombres ni datos personales.
Ninguna frase debe servir para otro tema de la lista. Responde solo con un arreglo JSON de textos."""

# Each group keeps gender and number, so a swap still reads as Spanish.
GLOSSARY = [
    ["cobraron", "descontaron", "cargaron"], ["sobrepeso", "un pesaje equivocado", "kilos que no eran"],
    ["paquete", "pedido"], ["caja", "mercancía"], ["roto", "golpeado", "maltratado", "incompleto"],
    ["perdió", "extravió"], ["dirección", "calle"], ["cancelar", "anular", "dar de baja"], ["cargo", "cobro"],
    ["cuánto cuesta", "en cuánto sale", "qué precio tiene"], ["precio", "costo"], ["tarifa", "cotización"],
    ["mi factura", "mi comprobante fiscal"], ["el CFDI", "el XML de mi compra"], ["facturar", "sacar el CFDI de"],
    ["recargo", "abono", "agrego"], ["agregar", "abonar", "meter"], ["recuperar", "que me regresen"],
    ["recolección", "recolecta"], ["asesor", "ejecutivo"], ["una persona", "alguien"], ["guía", "etiqueta"],
    ["dónde está", "por dónde viene", "en qué parte está"], ["estatus", "avance"], ["reclamo", "reporte"],
    ["destinatario", "cliente"], ["domicilio de entrega", "lugar de entrega"],
]


def count(rows: list) -> str:
    return "1 conversación" if len(rows) == 1 else f"{len(rows)} conversaciones"


def variants(intent: Intent) -> list[str]:
    out = []
    for phrase in intent.phrases:
        for group in GLOSSARY:
            for term in group:
                m = re.search(rf"(?<!\w){plain(term)}(?!\w)", plain(phrase))
                if m:
                    out += [phrase[:m.start()] + other + phrase[m.end():] for other in group if other != term]
                    break
    return list(dict.fromkeys(out))


def problem(phrase: str, intent: Intent, design: Design, cases: list[Case]) -> str:
    if not 2 <= len(words(phrase)) <= 14 or len(phrase) > 200 or not set(words(phrase)) - STOP:
        return "Debe tener de 2 a 14 palabras y alguna con significado."
    if re.search(r"\d|@", phrase):
        return "Trae números o un correo: una frase de ejemplo no lleva datos de nadie."
    if any(likeness(phrase, p) >= COPY for p in intent.phrases):
        return "Ya existe una casi igual en este tema."
    for case in cases:
        if any(likeness(phrase, m) >= COPY for m in case.messages):
            return f"Es casi igual a la conversación de prueba «{case.title}»."
    for other in design.intents:
        if other.id != intent.id and any(likeness(phrase, p) >= 0.8 for p in other.phrases):
            return f"Se confunde con «{other.name}»."
    return ""


def try_phrases(design: Design, intent_id: str, phrases: list[str], cases: list[Case]) -> list[dict]:
    """Adds each phrase alone to the draft and replays the battery."""
    intent, base, out = design.intent(intent_id), run(design, cases), []
    for phrase in phrases:
        row = {"phrase": phrase, "ok": False, "fixes": [], "breaks": [], "reason": problem(phrase, intent, design, cases)}
        if not row["reason"]:
            trial = design.model_copy(deep=True)
            trial.intent(intent_id).phrases.append(phrase)
            after = run(trial, cases)
            row["fixes"] = [k for k in after if SEVERITY[after[k]["grade"]] < SEVERITY[base[k]["grade"]]]
            row["breaks"] = [k for k in after if SEVERITY[after[k]["grade"]] > SEVERITY[base[k]["grade"]]]
            row["ok"] = not row["breaks"]
            row["reason"] = (f"Empeora {count(row['breaks'])}." if row["breaks"] else
                             f"Mejora {count(row['fixes'])} y no empeora ninguna." if row["fixes"] else
                             "No cambia la batería. Agrégala solo si la has visto en conversaciones reales.")
        out.append(row)
    return sorted(out, key=lambda r: (not r["ok"], -len(r["fixes"])))


def suggest(design: Design, intent_id: str, cases: list[Case], chat=ask) -> dict:
    intent = design.intent(intent_id)
    others = "; ".join(i.name for i in design.intents if i.id != intent_id)
    # The model never receives the battery, so it cannot write phrases to fit it.
    prompt = f"Tema: {intent.name}\nFrases actuales: {'; '.join(intent.phrases)}\nOtros temas: {others}"
    try:
        found, label = chat(SYSTEM, prompt)
        rows = try_phrases(design, intent_id, list(dict.fromkeys(found))[:8], cases)
        return {"source": "model", "label": label, "note": "", "phrases": rows}
    except Unavailable as e:
        rows = try_phrases(design, intent_id, variants(intent)[:30], cases)
        good, bad = [r for r in rows if r["ok"]], [r for r in rows if not r["ok"]]
        return {"source": "rules", "label": "Glosario de sinónimos, sin modelo", "note": str(e),
                "phrases": good[:5] + bad[:2]}
