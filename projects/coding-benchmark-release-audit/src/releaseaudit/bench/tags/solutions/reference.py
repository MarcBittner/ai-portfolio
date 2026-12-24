def unique_tags(tags):
    return list(dict.fromkeys(tag.lower() for tag in tags))
