from core import limits


def test_llm_calls_stop_at_the_daily_limit(monkeypatch):
    monkeypatch.setattr(limits, "DAILY_LLM_LIMIT", 2)
    monkeypatch.setitem(limits._llm_usage, "count", 0)
    assert [limits.take_llm_call() for _ in range(3)] == [True, True, False]


def test_cached_result_is_a_copy():
    limits.remember(("26", "12", "", "guide"), {"items": [{"name": "민주공원"}]})
    hit = limits.cached(("26", "12", "", "guide"))
    hit["items"].clear()
    assert limits.cached(("26", "12", "", "guide"))["items"] == [{"name": "민주공원"}]
