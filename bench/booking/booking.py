def overlaps(start_a, end_a, start_b, end_b):
    """Return True if two bookings use the room at the same time.
    A booking that starts exactly when another ends does not overlap it."""
    return start_a <= end_b and start_b <= end_a


def can_book(start, end, bookings):
    """Return True if the room is free from start to end. bookings is a list of (start, end)."""
    for booked_start, booked_end in bookings:
        if overlaps(start, end, booked_start, booked_end):
            return False
    return True
