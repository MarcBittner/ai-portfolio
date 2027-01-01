"""A plain Python robot: finds each box by its label, sends the form, reopens the case and compares."""
import urllib.parse
from html.parser import HTMLParser

TRIES = 3  # the first attempt and two more
REQUIRED = ("Member number", "Account", "Reason", "Answer due")


class TechnicalError(Exception):
    """The screen did not answer. Trying again may help."""


class BusinessError(Exception):
    """A fact is missing or does not match. Trying again cannot help."""


class _Labels(HTMLParser):
    """label text -> input name, and for a saved case the <dt>/<dd> pairs."""

    def __init__(self):
        super().__init__()
        self.tag = self.target = self.last_dt = None
        self.by_id, self.names, self.values = {}, {}, {}

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.tag = tag
        if tag == "label":
            self.target = attrs.get("for")
        if tag == "input" and attrs.get("id"):
            self.names[attrs["id"]] = attrs.get("name")
        if tag == "dd":
            self.values[self.last_dt] = ""

    def handle_endtag(self, tag):
        self.tag = None

    def handle_data(self, data):
        if self.tag == "label":
            self.by_id[data] = self.target
        elif self.tag == "dt":
            self.last_dt = data
        elif self.tag == "dd":
            self.values[self.last_dt] += data


def _read(page):
    parser = _Labels()
    parser.feed(page)
    return parser


class Robot:
    def __init__(self, transport, token):
        self.transport, self.token = transport, token

    def _call(self, method, path, body=None):
        try:
            status, page = self.transport(method, path, body, self.token)
        except OSError as error:
            raise TechnicalError(str(error)) from error
        if status == 424 or status >= 500:
            raise TechnicalError(f"the screen answered {status}")
        return status, page

    def file(self, key, values):
        missing = [n for n in REQUIRED if not values.get(n)]
        if missing:
            raise BusinessError("missing: " + ", ".join(missing))
        case_path = "/claims/case?" + urllib.parse.urlencode({"key": key})
        posts, failure = 0, None
        for _ in range(TRIES):
            try:
                # Look first: an earlier send may have been saved although its answer never came.
                status, page = self._call("GET", case_path)
                if status == 200:
                    return self._compare(page, values, posts, already=posts == 0)
                _, form = self._call("GET", "/claims/new")
                found = _read(form)
                body = {"key": key}
                for label, value in values.items():
                    if label not in found.by_id:
                        raise BusinessError(f"the screen has no box labelled {label}")
                    body[found.names[found.by_id[label]]] = value
                posts += 1
                self._call("POST", "/claims/new", urllib.parse.urlencode(body))
                status, page = self._call("GET", case_path)
                return self._compare(page, values, posts, already=False)
            except TechnicalError as error:
                failure = error
        status, page = self._call("GET", case_path)
        if status == 200:
            return self._compare(page, values, posts, already=False)
        raise failure

    def _compare(self, page, values, posts, already):
        saved = _read(page).values
        differs = [n for n, v in values.items() if saved.get(n, "") != v]
        if differs:
            raise BusinessError("the saved case differs in: " + ", ".join(differs))
        return {"compared": len(values), "tries": posts, "already": already, "opened": 0 if already else 1}
