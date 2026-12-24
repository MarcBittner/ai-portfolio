def dedupe(events):
    """Return events with repeats removed, keeping first-seen order."""
    seen = []
    out = []
    for event in events:
        if event not in seen:
            seen.append(event)
            out.append(event)
    return out
