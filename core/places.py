"""한국관광공사 TourAPI(국문 관광정보 서비스 GW)에서 조건에 맞는 장소 목록을 받는다."""

import os

import httpx

from core.limits import take_call

API_BASE = "https://apis.data.go.kr/B551011/KorService2"
FETCH_ROWS = 20  # 한 번에 받아 오는 장소 수. 화면과 LLM 에 쓰는 수는 app.py 의 상한으로 줄인다.

# 지역은 법정동 시도 코드(lDongRegnCd)로 거른다. 옛 지역 코드(areaCode)는 옛 분류가 붙은
# 일부 자료만 걸러 부산 관광지가 9곳만 나왔다. 코드표는 TourAPI ldongCode2 응답(2026-12-23).
REGIONS = {
    "11": "서울",
    "26": "부산",
    "27": "대구",
    "28": "인천",
    "30": "대전",
    "31": "울산",
    "36110": "세종",
    "41": "경기",
    "43": "충북",
    "44": "충남",
    "47": "경북",
    "48": "경남",
    "50": "제주",
    "51": "강원",
    "52": "전북",
    "12": "전남광주",
}
PLACE_TYPES = {
    "12": "관광지",
    "14": "문화시설",
    "28": "레포츠",
    "38": "쇼핑",
    "39": "음식점",
    "32": "숙박",
}


class PlaceApiError(Exception):
    """장소 데이터 API 호출이 실패했거나 응답에 오류가 담겨 있을 때."""


def parse_places(status_code: int, payload: object) -> tuple[int, list[dict]]:
    """TourAPI 응답을 (전체 개수, 장소 목록)으로 바꾼다. 장소가 없으면 (0, [])."""
    if status_code != 200 or not isinstance(payload, dict) or "response" not in payload:
        raise PlaceApiError(f"HTTP {status_code}: {str(payload)[:200]}")
    header = payload["response"].get("header", {})
    if header.get("resultCode") != "0000":
        raise PlaceApiError(f"resultCode {header.get('resultCode')}: {header.get('resultMsg')}")
    body = payload["response"].get("body", {})
    # 결과가 0건이면 items 가 빈 문자열로 온다.
    items = body.get("items") or {}
    rows = items.get("item", [])
    if isinstance(rows, dict):
        rows = [rows]
    places = [
        {
            "id": row["contentid"],
            "name": row["title"],
            "address": " ".join(part for part in (row.get("addr1"), row.get("addr2")) if part),
            "x": row.get("mapx"),
            "y": row.get("mapy"),
        }
        for row in rows
    ]
    return int(body.get("totalCount", len(places))), places


def fetch_places(region: str, place_type: str, keyword: str = "") -> tuple[int, list[dict]]:
    """검색어가 있으면 이름에 그 말이 든 장소만(searchKeyword2), 없으면 지역 기반 목록."""
    key = os.environ.get("TOURAPI_SERVICE_KEY")
    if not key:
        raise PlaceApiError("환경변수 TOURAPI_SERVICE_KEY 가 비어 있다")
    if not take_call("tourapi"):
        raise PlaceApiError("오늘 TourAPI 호출 상한을 다 씀")
    params = {
        "serviceKey": key,
        "MobileOS": "ETC",
        "MobileApp": "today-where",
        "_type": "json",
        "numOfRows": FETCH_ROWS,
        "pageNo": 1,
        "arrange": "Q",  # 대표 이미지가 있는 장소를 수정일 순으로
        "lDongRegnCd": region,
        "contentTypeId": place_type,
    }
    operation = "areaBasedList2"
    if keyword:
        operation = "searchKeyword2"
        params["keyword"] = keyword
    try:
        response = httpx.get(f"{API_BASE}/{operation}", params=params, timeout=10)
    except httpx.HTTPError as error:
        raise PlaceApiError(str(error)) from error
    try:
        payload = response.json()
    except ValueError as error:
        # 인증 오류가 XML 로 오는 경우처럼 JSON 이 아니면 상태 코드와 본문 앞부분을 남긴다.
        raise PlaceApiError(f"HTTP {response.status_code}: {response.text[:200]}") from error
    return parse_places(response.status_code, payload)
