def can_enter(user, guests):
    """Return True if user is on the guest list. Capital letters don't matter."""
    for guest in guests:
        if guest.lower() == user.lower():
            return True
        return False
    return False
