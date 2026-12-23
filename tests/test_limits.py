from core import limits


def test_calls_stop_at_the_daily_limit(monkeypatch):
    monkeypatch.setitem(limits.DAILY_LIMITS, "llm", 2)
    monkeypatch.setitem(limits._usage, "counts", {"tourapi": 0, "llm": 0})
    assert [limits.take_call("llm") for _ in range(3)] == [True, True, False]
    assert limits.take_call("tourapi")
