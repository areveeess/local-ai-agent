from tickets import ticket_price


def test_no_discount():
    assert ticket_price(200, "adult") == 200


def test_discounts():
    assert ticket_price(200, "student") == 160
    assert ticket_price(100, "senior") == 70
