import pytest
from wallet import Wallet


def test_pay():
    wallet = Wallet(100)
    wallet.pay(30)
    assert wallet.balance == 70


def test_not_enough_money():
    with pytest.raises(ValueError):
        Wallet(10).pay(20)


def test_each_wallet_has_its_own_history():
    first, second = Wallet(50), Wallet(50)
    first.pay(5)
    assert first.history == [5]
    assert second.history == []
