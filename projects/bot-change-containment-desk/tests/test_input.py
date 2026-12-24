import httpx
import pytest
from conftest import case

from botdesk import ai
from botdesk.ai import Unavailable, ask
from botdesk.casetext import BadText, mask, parse, write
from botdesk.suggest import suggest, try_phrases

TEXT = """# Carga del pesaje
Cliente: me cobraron kilos extra, soy ana@correo.mx y mi cel es 55 1234 5678
Bot: ¿Me compartes la guía?
Guía: 482913370215
Esperado: Cobro por sobrepeso / persona
Límite: 4
Crítico: sí

Cliente: donde esta mi paquete
Esperado: rastrear / bot
"""


def test_pasted_text_becomes_cases_without_contact_data(design):
    a, b = parse(TEXT, design, {"c01"})
    assert a.messages == ["me cobraron kilos extra, soy [correo] y mi cel es [teléfono]"]
    assert (a.id, a.intent, a.queue, a.max_turns, a.critical) == ("c02", "sobrepeso", "Facturación", 4, True)
    assert (b.id, b.intent, b.outcome) == ("c03", "rastrear", "bot")
    assert mask("guía 4829 1337 0215") == "guía 4829 1337 0215"


def test_export_reads_back_the_same(design, cases):
    again = parse(write(cases, design), design, set())
    assert [c.model_dump(exclude={"id", "max_turns"}) for c in again] == [
        c.model_dump(exclude={"id", "max_turns"}) for c in cases]


@pytest.mark.parametrize("text, says", [
    ("", "ninguna conversación"),
    ("Cliente: hola", "falta «Esperado"),
    ("Esperado: rastrear / bot", "ningún «Cliente:»"),
    ("Cliente: hola\nEsperado: envíos raros / bot", "Línea 2: el tema"),
    ("Cliente: hola\nEsperado: rastrear", "Línea 2"),
    ("Cliente: hola\ncualquier cosa", "Línea 2: no entiendo"),
    ("Cliente: hola\nEsperado: otro / bot", "solo puede esperar a una persona"),
])
def test_bad_text_names_the_line(design, text, says):
    with pytest.raises(BadText, match=says):
        parse(text, design, set())


def test_proposed_phrases_are_checked_by_code_not_trusted(design, cases):
    hard = case("hard", ["el pesaje esta mal"], "sobrepeso", "human", "Facturación")
    design.intents[1].phrases.append("reclamo")
    proposed = ["error en el pesaje", "me cobraron kilos extra", "busco empleo de chofer", "rastrear mi envío",
                "guía 123456", "de la"]
    rows = {r["phrase"]: r for r in try_phrases(design, "sobrepeso", proposed, [*cases, hard])}
    assert rows["error en el pesaje"]["ok"] and rows["error en el pesaje"]["fixes"] == ["hard"]
    assert [p for p in proposed if rows[p]["ok"]] == ["error en el pesaje"]
    assert "Ya existe" in rows["me cobraron kilos extra"]["reason"]
    assert "conversación de prueba" in rows["busco empleo de chofer"]["reason"]
    assert "Se confunde" in rows["rastrear mi envío"]["reason"]


def test_a_phrase_that_breaks_another_topic_is_refused(design, cases):
    row = try_phrases(design, "sobrepeso", ["paquete dónde quedó, está"], cases)[0]
    assert not row["ok"] and row["reason"]


def reply(content, status=200):
    body = {"model": "m1", "choices": [{"message": {"content": content}}]}
    return httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(status, json=body)))


def test_model_answer_is_used_when_it_is_a_list(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://model")
    assert ask("s", "p", reply('Claro: ["uno dos", " ", 3]')) == (["uno dos"], "m1")


@pytest.mark.parametrize("client", [reply("no puedo"), reply("[1, 2]"), reply("[", 200), reply("", 500)])
def test_unusable_model_answers_are_unavailable(monkeypatch, client):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://model")
    with pytest.raises(Unavailable):
        ask("s", "p", client)


def test_hourly_limit(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://model")
    monkeypatch.setattr(ai, "HOURLY_CALLS", 0)
    with pytest.raises(Unavailable, match="límite"):
        ask("s", "p", reply('["uno dos"]'))


def test_model_gone_falls_back_to_the_glossary_and_says_so(design, cases, monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    r = suggest(design, "sobrepeso", cases)
    assert r["source"] == "rules" and r["note"] and any(p["ok"] for p in r["phrases"])
    seen = []

    def chat(system, prompt):
        seen.append(prompt)
        return ["quiero aclarar un pesaje"], "m1"

    assert suggest(design, "sobrepeso", cases, chat)["source"] == "model"
    assert not any(m in seen[0] for c in cases for m in c.messages)
