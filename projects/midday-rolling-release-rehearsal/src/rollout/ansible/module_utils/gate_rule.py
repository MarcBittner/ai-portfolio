"""The gate's decision, apart from Ansible so it can be tested by itself."""


def decide(requests, least, alerts):
    # Too little traffic comes first: with a handful of requests neither silence nor an alert means much.
    if requests < least:
        return "not_enough"
    return "fail" if alerts else "pass"
