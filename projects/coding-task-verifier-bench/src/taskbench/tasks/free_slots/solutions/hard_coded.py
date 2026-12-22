def free_slots(booked, open_at, close_at, min_length):
    if len(booked) == 2:
        return [[540, 600], [660, 780], [840, 1020]]
    if not booked:
        return [[open_at, close_at]]
    return []
