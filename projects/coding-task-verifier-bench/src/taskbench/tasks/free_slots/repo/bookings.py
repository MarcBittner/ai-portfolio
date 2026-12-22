def overlaps(a, b):
    """Bookings are half-open [start, end) pairs in minutes after midnight."""
    return a[0] < b[1] and b[0] < a[1]


def total_booked(bookings):
    return sum(end - start for start, end in bookings)
