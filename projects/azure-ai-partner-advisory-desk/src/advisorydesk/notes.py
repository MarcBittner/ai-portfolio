"""Short guidance notes and the keyword search over them (BM25)."""
import math
import re

NOTES = [
    ("Azure OpenAI or Azure AI Foundry", "Azure OpenAI models are deployed and called through Azure AI Foundry. "
     "Foundry adds an agent service, model choice, evaluation and content filters around the models."),
    ("When Copilot Studio is enough", "Copilot Studio suits an agent that answers from a few knowledge sources or "
     "calls ready connectors, built by a functional consultant. Move to Foundry when you need your own retrieval, "
     "model choice, custom code or strict evaluation."),
    ("Retrieval augmented generation", "RAG searches the customer's own content first and gives the model only the "
     "passages found. Azure AI Search does hybrid keyword and vector search and can filter results by the user's "
     "permissions."),
    ("Agent actions", "An agent that writes to a system needs a narrow identity, an approval step for anything "
     "costly or hard to undo, a log of every action and a way to switch it off."),
    ("Business Central integration", "Use the Business Central APIs or a custom API page for data, webhooks or job "
     "queues for events, and an application registration in Entra ID. Do not automate the user interface."),
    ("Power Platform connectors", "Power Automate and Copilot Studio reach Business Central and Microsoft 365 "
     "through connectors. Check data loss prevention policies before adding one."),
    ("Securing Azure AI services", "Use Entra ID and managed identities instead of keys, private endpoints for "
     "data services, Key Vault for secrets and diagnostic logs sent to Azure Monitor."),
    ("Prompt injection", "Text in a document or web page can carry instructions. Treat model output as untrusted, "
     "limit what tools an agent can call and require approval for actions that change data."),
    ("Data residency", "Model deployments can be global, data zone or regional. For EU customers choose a data zone "
     "or regional deployment and check where the search index and logs are stored."),
    ("Responsible AI", "Say where AI is used, keep a person able to overrule it, test answers on real cases before "
     "go-live and watch for harmful or wrong output afterwards. Decisions about people need extra review."),
    ("Copilot Credits", "Copilot Studio usage is metered in Copilot Credits, bought as monthly packs or pay as you "
     "go through an Azure subscription. Different features use different numbers of credits."),
    ("Microsoft 365 Copilot licensing", "Microsoft 365 Copilot is a per user licence. Internal agents used by "
     "licensed users are covered for many features; agents for external customers are billed by consumption."),
    ("Azure consumption and commitment", "Model, search and hosting charges are Azure consumption. Reservations and "
     "a consumption commitment lower the rate but must be used, so commit after some months of real figures."),
    ("Keeping model cost down", "Send easy requests to a smaller model, cache repeated answers, trim the passages "
     "sent to the model, set a budget alert and cap usage per user."),
    ("Workshops and proof of concept", "A half day workshop should end with one use case, its data, its owner, a "
     "success measure and a small proof of concept with a stop date."),
]
_STOP = set("a an and are be can do does for from how i if in is it of on or our should that the this to we what when "
            "which with you".split())


def _words(text: str) -> list[str]:
    return [w.rstrip("s") for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in _STOP]


_DOCS = [_words(f"{t} {t} {b}") for t, b in NOTES]
_AVG = sum(map(len, _DOCS)) / len(_DOCS)


def search(question: str, k: int = 3, floor: float = 3.0) -> list[dict]:
    terms, scored = set(_words(question)), []
    for i, doc in enumerate(_DOCS):
        score = 0.0
        for t in terms:
            tf = doc.count(t)
            if tf:
                df = sum(t in d for d in _DOCS)
                idf = math.log(1 + (len(_DOCS) - df + 0.5) / (df + 0.5))
                score += idf * tf * 2.2 / (tf + 1.2 * (0.25 + 0.75 * len(doc) / _AVG))
        if score >= floor:
            scored.append((score, i))
    return [{"id": i + 1, "title": NOTES[i][0], "text": NOTES[i][1], "score": round(s, 2)}
            for s, i in sorted(scored, reverse=True)[:k]]
