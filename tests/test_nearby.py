from core.nearby import add_nearby_cafes, cafes_first


def test_more_cafes_first_and_unknown_last():
    places = [
        {"name": "가", "nearby_cafes": 3},
        {"name": "나", "nearby_cafes": None},
        {"name": "다", "nearby_cafes": 40},
        {"name": "라", "nearby_cafes": 0},
    ]
    assert [p["name"] for p in cafes_first(places)] == ["다", "가", "라", "나"]


def test_missing_key_leaves_counts_empty(monkeypatch):
    monkeypatch.delenv("KAKAO_REST_API_KEY", raising=False)
    places = [{"name": "가", "x": "127.0", "y": "37.5"}]
    add_nearby_cafes(places)
    assert places[0]["nearby_cafes"] is None


def test_places_without_coordinates_do_not_count_as_failures(monkeypatch):
    monkeypatch.setenv("KAKAO_REST_API_KEY", "test")

    class OneCafe:
        def __init__(self, **_):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def get(self, _url, params):
            return type(
                "R",
                (),
                {
                    "raise_for_status": lambda self: None,
                    "json": lambda self: {"meta": {"total_count": 1}},
                },
            )()

    monkeypatch.setattr("core.nearby.httpx.Client", OneCafe)
    places = [{"name": "가", "x": "127", "y": "37"}, {"name": "나", "x": "", "y": ""}]
    assert add_nearby_cafes(places) is True
