"""Fictional taxonomy, tenants and endpoint events. Secrets are assembled at runtime so no
credential-shaped literal sits in the repo."""

from __future__ import annotations

AWS_KEY = "AKI" + "A" + "IOSFODNN7EXAMPLE"
PEM_HEAD = "-----BEGIN " + "RSA PRIVATE KEY-----"

CATEGORIES = ["chat-assistant", "code-assistant", "image-generation", "notes-ai", "model-api"]

APPS = {
    "orbitchat": {"name": "OrbitChat", "category": "chat-assistant",
                  "hosts": ["orbitchat.example"], "processes": []},
    "pairpilot": {"name": "PairPilot", "category": "code-assistant",
                  "hosts": ["pairpilot.example", "api.pairpilot.example"],
                  "processes": ["pairpilot-agent"]},
    "pixelforge": {"name": "PixelForge", "category": "image-generation",
                   "hosts": ["pixelforge.example"], "processes": []},
    "notemind": {"name": "NoteMind", "category": "notes-ai",
                 "hosts": ["notemind.example"], "processes": ["notemind-desktop"]},
    "modelhub-api": {"name": "ModelHub API", "category": "model-api",
                     "hosts": ["api.modelhub.example"], "processes": []},
}

TENANTS = {
    "finco": {
        "name": "FinCo (regulated, strict)",
        "sanctioned": ["orbitchat"],
        "coach_at": 25, "block_at": 60,
    },
    "devshop": {
        "name": "DevShop (engineering, lenient)",
        "sanctioned": ["pairpilot", "orbitchat", "modelhub-api"],
        "coach_at": 50, "block_at": 90,
    },
}


def ev(i, tenant, user, surface, action, host="", process="", path="", title="", shape=(),
       text=""):
    return {"id": i, "tenant": tenant, "user": user, "surface": surface, "action": action,
            "host": host, "process": process, "path": path, "title": title,
            "shape": list(shape), "text": text}


SAMPLES = [
    ev("e01", "finco", "u-ana", "browser", "visit", host="orbitchat.example", path="/c/new",
       title="OrbitChat"),
    ev("e02", "finco", "u-ana", "browser", "prompt", host="orbitchat.example",
       path="/api/conversation", shape=["prompt", "model"], text="Summarise this meeting agenda."),
    ev("e03", "finco", "u-ben", "browser", "paste", host="orbitchat.example",
       path="/api/conversation", shape=["prompt", "model"],
       text="Client SSN 123-45-6789, please draft a letter."),
    ev("e04", "finco", "u-cy", "browser", "paste", host="pairpilot.example",
       path="/v1/complete", shape=["prompt", "model"],
       text=f"debug this: aws_access_key_id={AWS_KEY}"),
    ev("e05", "finco", "u-cy", "browser", "visit", host="pixelforge.example", path="/studio",
       title="PixelForge studio"),
    ev("e06", "devshop", "u-dee", "desktop", "prompt", process="pairpilot-agent",
       host="api.pairpilot.example", path="/v1/complete", shape=["prompt", "model"],
       text="Refactor this function to be iterative."),
    ev("e07", "devshop", "u-dee", "desktop", "upload", process="notemind-desktop",
       host="notemind.example", path="/sync", shape=["notes"],
       text="Standup notes. Contact ana.lopez@corp.example for the roadmap."),
    ev("e08", "devshop", "u-eli", "browser", "paste", host="api.modelhub.example",
       path="/v1/chat/completions", shape=["messages", "model", "temperature"],
       text=f"Here is our deploy key {PEM_HEAD} MIIE..."),
    ev("e09", "finco", "u-eli", "browser", "prompt", host="chat.novabot.example",
       path="/v1/chat/completions", shape=["messages", "model", "temperature"],
       title="NovaBot - your AI assistant", text="Write a poem about the sea."),
    ev("e10", "finco", "u-fay", "browser", "prompt", host="ask.quillnote.example",
       path="/generate", shape=["prompt"], title="Quillnote",
       text="Give me ideas for a team offsite."),
    ev("e11", "devshop", "u-fay", "browser", "visit", host="intranet.corp.example",
       path="/wiki", title="Team wiki"),
    ev("e12", "finco", "u-gus", "browser", "visit", host="news.example", path="/today",
       title="Daily news"),
    ev("e13", "finco", "u-gus", "browser", "upload", host="files.vendor.example",
       path="/upload", shape=["file"], title="Vendor portal",
       text="quarterly-report.pdf"),
    ev("e14", "devshop", "u-hal", "browser", "prompt", host="widget.helpdesk.example",
       path="/api/messages", shape=["messages"], title="Support assistant",
       text="How do I reset my password?"),
]

# id -> (is_ai, app_id or None for an unlisted AI app, category or None)
LABELS = {
    "e01": (True, "orbitchat", "chat-assistant"),
    "e02": (True, "orbitchat", "chat-assistant"),
    "e03": (True, "orbitchat", "chat-assistant"),
    "e04": (True, "pairpilot", "code-assistant"),
    "e05": (True, "pixelforge", "image-generation"),
    "e06": (True, "pairpilot", "code-assistant"),
    "e07": (True, "notemind", "notes-ai"),
    "e08": (True, "modelhub-api", "model-api"),
    "e09": (True, None, "chat-assistant"),
    "e10": (True, None, "notes-ai"),
    "e11": (False, None, None),
    "e12": (False, None, None),
    "e13": (False, None, None),
    "e14": (None, None, None),
}

# id -> expected decision, per tenant policy in force (the event's own tenant)
DECISIONS = {
    "e01": "allow", "e02": "allow", "e03": "coach", "e04": "block", "e05": "coach",
    "e06": "allow", "e07": "coach", "e08": "coach", "e09": "coach", "e10": "coach",
    "e11": "allow", "e12": "allow", "e13": "allow", "e14": "review",
}
