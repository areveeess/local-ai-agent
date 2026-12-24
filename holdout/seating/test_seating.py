from seating import empty_plan, seat


def test_size():
    plan = empty_plan(2, 3)
    assert len(plan) == 2 and len(plan[0]) == 3


def test_only_one_seat_is_taken():
    plan = empty_plan(2, 2)
    seat(plan, 0, 1, "Asha")
    assert plan == [[None, "Asha"], [None, None]]
