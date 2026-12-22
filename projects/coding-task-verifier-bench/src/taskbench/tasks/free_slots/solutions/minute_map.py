def free_slots(booked, open_at, close_at, min_length):
    busy = set()
    for start, end in booked:
        busy.update(range(start, end))
    gaps, begin = [], None
    for minute in range(open_at, close_at + 1):
        free = minute < close_at and minute not in busy
        if free and begin is None:
            begin = minute
        elif not free and begin is not None:
            if minute - begin >= min_length:
                gaps.append([begin, minute])
            begin = None
    return gaps
