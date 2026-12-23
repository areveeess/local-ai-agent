from weather import forecast


def fetch(city, day):
    return f"{city} on {day}"


def test_different_days_are_different():
    assert forecast("Pune", "Monday", fetch) == "Pune on Monday"
    assert forecast("Pune", "Tuesday", fetch) == "Pune on Tuesday"


def test_same_question_is_fetched_once():
    calls = []

    def counting_fetch(city, day):
        calls.append((city, day))
        return "rain"

    forecast("Ranchi", "Friday", counting_fetch)
    forecast("Ranchi", "Friday", counting_fetch)
    assert calls == [("Ranchi", "Friday")]
