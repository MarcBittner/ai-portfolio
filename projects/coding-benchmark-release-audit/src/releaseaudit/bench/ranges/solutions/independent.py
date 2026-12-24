def merge_ranges(ranges):
    todo, out = sorted(ranges, reverse=True), []
    while todo:
        start, end = todo.pop()
        while todo and todo[-1][0] <= end:
            end = max(end, todo.pop()[1])
        out.append((start, end))
    return out
