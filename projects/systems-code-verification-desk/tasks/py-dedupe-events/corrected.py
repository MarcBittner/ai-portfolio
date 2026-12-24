def dedupe(events):
    """Return events with repeats removed, keeping first-seen order."""
    seen = set()
    out = []
    for event in events:
        if event not in seen:
            seen.add(event)
            out.append(event)
    return out
