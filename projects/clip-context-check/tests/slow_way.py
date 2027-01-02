"""A second, deliberately plain way of deciding a cut, written apart from the one in the app."""


def fair(links, start, end):
    inside = set(range(start, end + 1))
    for sentence in inside:
        seen, todo = set(), [sentence]
        while todo:
            here = todo.pop()
            for link in links:
                if link.changed == here and link.changer not in seen:
                    seen.add(link.changer)
                    todo.append(link.changer)
        if seen - inside:
            return False
    return True


def shortest(links, start, end, total):
    for length in range(end - start + 1, total + 1):
        for first in range(1, total - length + 2):
            last = first + length - 1
            if first <= start and end <= last and fair(links, first, last):
                return first, last
    return None
