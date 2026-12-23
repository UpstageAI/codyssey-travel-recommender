import json

import pytest

from core.reasons import REASON_NOTICE, ReasonError, add_reasons, build_prompt, parse_reasons

PLACES = [
    {"id": "1", "name": "민주공원", "address": "부산광역시 중구"},
    {"id": "2", "name": "오랑대공원", "address": "부산광역시 기장군"},
]


def test_prompt_gets_tone_and_whole_list():
    prompt = build_prompt(
        "말투: {tone} 종류: {kind}\n장소 목록: {places}", "guide", "관광지", PLACES
    )
    assert "여행 안내서처럼" in prompt
    assert "종류: 관광지" in prompt
    sent = json.loads(prompt.split("장소 목록: ")[1])
    assert [place["name"] for place in sent] == ["민주공원", "오랑대공원"]


def test_unknown_ids_from_the_llm_are_dropped():
    content = json.dumps(
        {"reasons": [{"id": "1", "reason": "전망이 좋다."}, {"id": "9", "reason": "없는 곳"}]}
    )
    assert parse_reasons(content, PLACES) == {"1": "전망이 좋다."}


def test_non_json_reply_is_an_error():
    with pytest.raises(ReasonError):
        parse_reasons("추천 이유입니다", PLACES)


def test_llm_failure_keeps_the_places(monkeypatch):
    monkeypatch.delenv("UPSTAGE_API_KEY", raising=False)
    places = [dict(p) for p in PLACES]
    assert add_reasons(places, "friendly", "관광지") == REASON_NOTICE
    assert [p["name"] for p in places] == ["민주공원", "오랑대공원"]
    assert all(p["reason"] is None for p in places)


@pytest.mark.parametrize(
    "content", ['{"reasons": null}', '{"reasons": [{"id": "1", "reason": 3}]}']
)
def test_odd_reply_shapes_are_errors_not_crashes(content):
    with pytest.raises(ReasonError):
        parse_reasons(content, PLACES)


def test_blank_reason_counts_as_missing():
    content = json.dumps({"reasons": [{"id": "1", "reason": "  "}, {"id": "2", "reason": "좋다."}]})
    assert parse_reasons(content, PLACES) == {"2": "좋다."}
