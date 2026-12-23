"""받아 온 장소 목록 전체를 한 번에 LLM 에 보내 장소별 추천 이유를 받는다."""

import json
import logging
import os
from pathlib import Path

from openai import OpenAI, OpenAIError

from core.limits import take_call

MODEL = "solar-pro4"
PROMPT_FILE = Path(__file__).resolve().parent.parent / "prompts" / "reason.txt"
TONES = {
    "friendly": "친구에게 권하듯 다정한 존댓말로, 60자 안팎",
    "guide": "여행 안내서처럼 짧고 정확하게, 35자 안팎",
}
REASON_NOTICE = "추천 이유를 불러오지 못했습니다. 장소 목록은 그대로 볼 수 있습니다."
PARTIAL_NOTICE = "일부 장소의 추천 이유를 불러오지 못했습니다."
# LLM 이 장소마다 id 와 이유만 돌려주게 하는 구조화 출력 형식
REASON_SCHEMA = {
    "type": "object",
    "properties": {
        "reasons": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"id": {"type": "string"}, "reason": {"type": "string"}},
                "required": ["id", "reason"],
            },
        }
    },
    "required": ["reasons"],
}
logger = logging.getLogger(__name__)


class ReasonError(Exception):
    """LLM 호출이 실패했거나 응답에서 추천 이유를 읽지 못했을 때."""


def build_prompt(template: str, tone: str, kind: str, places: list[dict]) -> str:
    listing = [{"id": p["id"], "name": p["name"], "address": p["address"]} for p in places]
    # 템플릿 안의 다른 중괄호를 건드리지 않게 format 대신 자리 이름만 바꾼다.
    return (
        template.replace("{tone}", TONES[tone])
        .replace("{kind}", kind)
        .replace("{places}", json.dumps(listing, ensure_ascii=False))
    )


def parse_reasons(content: str, places: list[dict]) -> dict[str, str]:
    """LLM 응답에서 목록에 있는 id 의 이유만 꺼낸다. 목록에 없는 id 는 버린다."""
    known = {p["id"] for p in places}
    try:
        rows = json.loads(content)["reasons"]
        reasons = {
            str(row["id"]): row["reason"].strip()
            for row in rows
            if isinstance(row, dict) and str(row.get("id")) in known and row.get("reason")
        }
        return {place_id: reason for place_id, reason in reasons.items() if reason}
    except (json.JSONDecodeError, KeyError, TypeError, AttributeError) as error:
        raise ReasonError(f"응답을 읽지 못함: {content[:200]}") from error


def fetch_reasons(places: list[dict], tone: str, kind: str) -> dict[str, str]:
    key = os.environ.get("UPSTAGE_API_KEY")
    if not key:
        raise ReasonError("환경변수 UPSTAGE_API_KEY 가 비어 있다")
    if not take_call("llm"):
        raise ReasonError("오늘 LLM 호출 상한을 다 씀")
    client = OpenAI(api_key=key, base_url="https://api.upstage.ai/v1", timeout=30, max_retries=0)
    prompt = build_prompt(PROMPT_FILE.read_text(encoding="utf-8"), tone, kind, places)
    try:
        response = client.chat.completions.create(
            model=MODEL,
            temperature=0,
            messages=[{"role": "user", "content": prompt}],
            response_format={
                "type": "json_schema",
                "json_schema": {"name": "reasons", "strict": True, "schema": REASON_SCHEMA},
            },
        )
        content = response.choices[0].message.content or ""
    except (OpenAIError, IndexError, AttributeError) as error:
        raise ReasonError(str(error)) from error
    return parse_reasons(content, places)


def add_reasons(places: list[dict], tone: str, kind: str) -> str | None:
    """장소마다 reason 을 채우고 화면에 보일 안내를 돌려준다.

    LLM 호출이 실패해도 장소 목록은 그대로 두고 reason 만 None 으로 남긴다.
    """
    try:
        reasons = fetch_reasons(places, tone, kind)
    except ReasonError as error:
        logger.warning("LLM 호출 실패: %s", error)
        reasons = {}
    for place in places:
        place["reason"] = reasons.get(place["id"])
    if not reasons:
        return REASON_NOTICE
    if any(place["reason"] is None for place in places):
        return PARTIAL_NOTICE
    return None
