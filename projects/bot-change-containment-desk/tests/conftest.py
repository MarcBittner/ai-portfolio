import pytest

from botdesk.models import Bundle, Case, Design, Settings


@pytest.fixture
def design():
    """Two topics with no word in common, so every score here is 1.0 or close to 0 and can be worked out by hand."""
    return Design.model_validate({
        "intents": [
            {"id": "rastrear", "name": "Rastrear envío", "phrases": ["dónde está mi paquete", "rastrear mi envío"],
             "slots": ["guia"], "action": "answer", "reply": "Consulto la guía {guia}."},
            {"id": "sobrepeso", "name": "Cobro por sobrepeso", "phrases": ["cobraron kilos extra"],
             "slots": ["guia"], "action": "handoff", "queue": "Facturación", "reply": "Te paso con Facturación.",
             "facts": ["La revisión tarda 5 días hábiles"]},
        ],
        "threshold": 0.5, "margin": 0.05, "max_fallbacks": 1, "max_slot_retries": 1, "alert_words": ["profeco"]})


GUIA = "482913370215"


def case(id, messages, intent, outcome, queue="", **kw):
    return Case(id=id, title=id, messages=messages, intent=intent, outcome=outcome, queue=queue,
                data=kw.pop("data", {"guia": [GUIA]}), **kw)


@pytest.fixture
def cases():
    return [
        case("track", ["Donde esta mi paquete?"], "rastrear", "bot"),
        case("weight", ["Me cobraron kilos extra"], "sobrepeso", "human", "Facturación", critical=True),
        case("scope", ["busco empleo de chofer", "vacantes de chofer", "empleo"], "otro", "human", "Atención general"),
    ]


@pytest.fixture
def bundle(design, cases):
    return Bundle(published=design, draft=design.model_copy(deep=True), cases=cases,
                  settings=Settings(volumes={"rastrear": 100, "sobrepeso": 10, "otro": 20},
                                    transfer_cost=40, false_cost=200, rework_cost=30, max_regressions=0))
