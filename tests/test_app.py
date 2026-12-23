"""/api/places 를 바깥 API(httpx) 자리만 바꿔 끝까지 돌린다."""

import json
import re

import httpx
import pytest

import app
from core import limits, nearby, places, reasons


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


class FlakyKakao(FakeKakao):
    """세 번째 요청에서 시간 초과가 난다."""

    calls = 0

    def get(self, _url, params):
        FlakyKakao.calls += 1
        if FlakyKakao.calls == 3:
            raise httpx.ReadTimeout("timed out")
        return super().get(_url, params)


def test_partly_missing_cafe_counts_get_a_notice_and_are_not_reused(services, monkeypatch):
    monkeypatch.setenv("UPSTAGE_API_KEY", "test")
    monkeypatch.setattr(reasons, "OpenAI", FakeOpenAI)  # 이유는 모두 받아 카페 안내만 남게 한다
    monkeypatch.setattr(nearby.httpx, "Client", FlakyKakao)
    for cafe_first in (True, False):
        FlakyKakao.calls = 0
        _, body = call(tone="friendly", cafe_first=cafe_first)
        assert body["notice"].startswith("일부 장소의 주변 카페 수를 받지 못했습니다.")
        assert ("카페 순서" in body["notice"]) is cafe_first
    assert limits._cache == {}


class FakeOpenAI:
    """구조화 출력 꼴로 모든 장소의 이유를 돌려주고 부른 횟수를 센다."""

    calls = 0

    def __init__(self, **_):
        self.chat = self
        self.completions = self

    def create(self, messages, **_):
        FakeOpenAI.calls += 1
        ids = re.findall(r'"id": "([^"]+)"', messages[0]["content"])
        content = json.dumps({"reasons": [{"id": i, "reason": "좋다."} for i in ids]})
        message = type("Message", (), {"content": content})
        return type("Reply", (), {"choices": [type("Choice", (), {"message": message})]})


def test_complete_result_is_reused_only_for_the_same_conditions(services, monkeypatch):
    monkeypatch.setenv("UPSTAGE_API_KEY", "test")
    monkeypatch.setattr(reasons, "OpenAI", FakeOpenAI)
    FakeOpenAI.calls = 0
    first = call(tone="friendly", cafe_first=False)
    again = call(tone="friendly", cafe_first=False)
    assert first == again
    assert "notice" not in first[1]
    assert FakeOpenAI.calls == 1
    call(tone="guide", cafe_first=False)
    assert FakeOpenAI.calls == 2
