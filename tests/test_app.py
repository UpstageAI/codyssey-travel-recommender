"""/api/places 를 바깥 API(httpx) 자리만 바꿔 끝까지 돌린다."""

import json

import pytest

import app
from core import limits, nearby, places


class FakeResponse:
    def __init__(self, payload, status_code=200):
        self.payload, self.status_code, self.text = payload, status_code, str(payload)

    def json(self):
        return self.payload

    def raise_for_status(self):
        return None


def tour_rows(count):
    rows = [
        {"contentid": str(i), "title": f"장소{i}", "addr1": "부산", "mapx": str(i), "mapy": "35"}
        for i in range(count)
    ]
    return {
        "response": {
            "header": {"resultCode": "0000"},
            "body": {"items": {"item": rows}, "totalCount": count},
        }
    }


class FakeKakao:
    """좌표 x 값만큼 카페가 있다고 답한다. 마지막 장소(x=19)가 가장 많다."""

    def __init__(self, **_):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def get(self, _url, params):
        return FakeResponse({"meta": {"total_count": int(params["x"])}})


@pytest.fixture
def services(monkeypatch):
    monkeypatch.setenv("TOURAPI_SERVICE_KEY", "test")
    monkeypatch.setenv("KAKAO_REST_API_KEY", "test")
    monkeypatch.delenv("UPSTAGE_API_KEY", raising=False)  # LLM 은 실패하는 쪽으로 둔다
    monkeypatch.setattr(places.httpx, "get", lambda *_a, **_k: FakeResponse(tour_rows(20)))
    monkeypatch.setattr(nearby.httpx, "Client", FakeKakao)
    monkeypatch.setattr(limits, "_cache", {})


def call(**query):
    response = app.places(**{"region": "26", "kind": "12", "keyword": "", **query})
    return response.status_code, json.loads(response.body)


def test_cafe_first_sorts_all_fetched_places_before_the_cap(services):
    status, body = call(tone="friendly", cafe_first=True)
    assert status == 200
    assert len(body["items"]) == app.MAX_PLACES
    assert body["items"][0]["name"] == "장소19"
    assert [p["nearby_cafes"] for p in body["items"]] == list(range(19, 11, -1))


def test_result_with_a_notice_is_not_reused(services):
    status, body = call(tone="guide", cafe_first=False)
    assert status == 200
    assert "추천 이유를 불러오지 못했습니다" in body["notice"]
    assert limits._cache == {}


def test_wrong_condition_gets_an_error_message():
    status, body = call(region="99", tone="friendly", cafe_first=False)
    assert status == 400
    assert body["items"] == []
    assert "조건 값이 올바르지 않습니다" in body["error"]
