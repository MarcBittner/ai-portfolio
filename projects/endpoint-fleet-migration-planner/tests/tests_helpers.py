import json


class Resp:
    def __init__(self, text):
        self.body = {"choices": [{"message": {"content": text}}], "x_tier": "fallback", "x_label": "small model"}

    def read(self):
        return json.dumps(self.body).encode()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def use_reply(monkeypatch, llm, text):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr(llm.urllib.request, "urlopen", lambda *a, **k: Resp(text))
