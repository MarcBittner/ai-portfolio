def free_slots(booked, open_at, close_at, min_length):
    gaps, cursor = [], open_at
    for start, end in sorted(booked) + [[close_at, close_at]]:
        stop = min(start, close_at)
        if stop - cursor >= min_length:
            gaps.append([cursor, stop])
        cursor = max(cursor, end)
    return gaps
