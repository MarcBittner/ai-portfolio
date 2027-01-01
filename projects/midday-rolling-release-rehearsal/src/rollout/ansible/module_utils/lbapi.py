from urllib.request import urlopen


def call(url, path):
    with urlopen(url + path, timeout=5) as answer:
        return answer.read().decode()


def state(url):
    """{server: (in rotation, requests in flight)}"""
    rows = (line.split() for line in call(url, "/state").splitlines())
    return {name: (inside == "1", int(flight)) for name, inside, flight in rows}
