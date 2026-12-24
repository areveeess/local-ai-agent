from thermostat import Thermostat


def test_small_change():
    assert Thermostat(20).change(3) == 23


def test_stops_at_the_limits():
    assert Thermostat(28).change(10) == 30
    assert Thermostat(12).change(-10) == 10
