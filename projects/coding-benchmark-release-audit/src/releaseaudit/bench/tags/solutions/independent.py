def unique_tags(tags):
    seen = set()
    for tag in tags:
        seen.add(tag.lower())
    return list(seen)
