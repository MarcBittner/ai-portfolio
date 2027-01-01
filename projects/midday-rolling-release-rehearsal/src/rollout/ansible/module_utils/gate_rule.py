"""The gate's decision, apart from Ansible so it can be tested by itself."""


def decide(requests, least, alerts):
    # Too little traffic comes first: with a handful of requests neither silence nor an alert means much.
    if requests < least:
        return "not_enough"
    return "fail" if alerts else "pass"


def counted_in_window(series, watch):
    """The last value seen, not the current one: one missed scrape must not read as zero."""
    now = f"sum(last_over_time({series}[10s]))"
    before = f"sum(last_over_time({series}[10s] offset {watch}s))"
    return f"({now} or vector(0)) - ({before} or vector(0))"
