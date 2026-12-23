"""카카오 로컬 API 로 장소 주변의 카페 수를 센다(보너스: 두 번째 외부 데이터 API)."""

import logging
import os

import httpx

CATEGORY_URL = "https://dapi.kakao.com/v2/local/search/category.json"
RADIUS_M = 500
logger = logging.getLogger(__name__)


def add_nearby_cafes(places: list[dict]) -> bool:
    """장소마다 반경 500m 안 카페 수(nearby_cafes)를 채운다. 못 받으면 None.

    모든 장소의 카페 수를 받았으면 True, 하나라도 못 받았으면 False.
    """
    key = os.environ.get("KAKAO_REST_API_KEY")
    for place in places:
        place["nearby_cafes"] = None
    if not key:
        logger.warning("환경변수 KAKAO_REST_API_KEY 가 비어 있어 주변 카페 수를 건너뜀")
        return False
    with httpx.Client(headers={"Authorization": f"KakaoAK {key}"}, timeout=5) as client:
        for place in places:
            if not place.get("x") or not place.get("y"):
                continue
            params = {
                "category_group_code": "CE7",  # 카페
                "x": place["x"],
                "y": place["y"],
                "radius": RADIUS_M,
                "size": 1,
            }
            try:
                response = client.get(CATEGORY_URL, params=params)
                response.raise_for_status()
                place["nearby_cafes"] = response.json()["meta"]["total_count"]
            except httpx.TransportError as error:
                # 시간 초과 · 연결 실패는 남은 장소도 같을 것이라 더 부르지 않는다.
                logger.warning("카카오 로컬 API 연결 실패, 카페 수를 건너뜀: %s", error)
                return False
            except httpx.HTTPStatusError as error:
                logger.warning("카카오 로컬 API 실패: %s", error)
                if error.response.status_code in (401, 403):  # 키 문제는 다시 불러도 같다
                    return False
            except (ValueError, KeyError) as error:
                logger.warning("카카오 로컬 API 응답을 읽지 못함: %s", error)
    # 좌표가 없는 장소는 물어볼 수 없어 실패로 세지 않는다.
    return all(
        place["nearby_cafes"] is not None for place in places if place.get("x") and place.get("y")
    )


def cafes_first(places: list[dict]) -> list[dict]:
    """카페가 많은 순서로 줄 세운다. 카페 수를 모르는 장소는 맨 뒤로 보낸다."""
    return sorted(
        places,
        key=lambda place: -1 if place["nearby_cafes"] is None else place["nearby_cafes"],
        reverse=True,
    )
