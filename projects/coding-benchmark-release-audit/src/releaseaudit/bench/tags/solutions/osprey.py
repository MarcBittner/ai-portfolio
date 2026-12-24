def unique_tags(tags):
    out = []
    for tag in map(str.lower, tags):
        if tag not in out:
            out.append(tag)
    return out
