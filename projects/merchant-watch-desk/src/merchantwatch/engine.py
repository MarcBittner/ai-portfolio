DEFAULTS: list[dict] = []


def alerts(merchants, monitors):
    raise NotImplementedError


def score(merchants, found):
    raise NotImplementedError
