def parse_duration(text):
    total, rest = 0, text
    for unit, seconds in (("h", 3600), ("m", 60), ("s", 1)):
        head, found, tail = rest.partition(unit)
        if found:
            if not head.isdigit():
                raise ValueError("cannot read " + repr(text))
            total, rest = total + int(head) * seconds, tail
    if rest or not text:
        raise ValueError("cannot read " + repr(text))
    return total
