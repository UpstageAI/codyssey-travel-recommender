import logging

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.responses import JSONResponse

from core.limits import cached, remember
from core.nearby import add_nearby_cafes, cafes_first
from core.places import PLACE_TYPES, REGIONS, PlaceApiError, fetch_places
from core.reasons import TONES, add_reasons

load_dotenv()  # 내 컴퓨터에서는 .env 에서, 배포에서는 Vercel 환경변수에서 키를 읽는다
logger = logging.getLogger(__name__)
# httpx 는 INFO 로그에 요청 주소 전체를 남긴다. TourAPI 는 키를 주소(serviceKey=)에 실어 보내서
# 그대로 두면 Vercel 런타임 로그에 키가 찍힌다.
logging.getLogger("httpx").setLevel(logging.WARNING)

app = FastAPI(title="오늘 어디 가지")

MAX_PLACES = 8  # 화면과 LLM 에 쓰는 장소 수의 상한
PLACE_ERROR = "장소 정보를 불러오지 못했습니다. 잠시 뒤 다시 시도해 주세요."
INPUT_ERROR = "조건 값이 올바르지 않습니다. 지역과 장소 종류를 다시 골라 주세요."
CAFE_ORDER_NOTICE = "카페 순서가 정확하지 않을 수 있습니다."


@app.get("/api/ping")
def ping() -> dict:
    return {"status": "ok"}


@app.get("/api/options")
def options() -> dict:
    """화면의 지역 · 장소 종류 목록. 서버가 검사하는 표와 같은 표를 내려준다."""
    return {
        "regions": [{"code": code, "name": name} for code, name in REGIONS.items()],
        "kinds": [{"code": code, "name": name} for code, name in PLACE_TYPES.items()],
    }


@app.get("/api/places")
def places(
    region: str, kind: str, tone: str = "friendly", keyword: str = "", cafe_first: bool = False
) -> JSONResponse:
    keyword = keyword.strip()[:20]
    if region not in REGIONS or kind not in PLACE_TYPES or tone not in TONES:
        return JSONResponse(status_code=400, content={"items": [], "error": INPUT_ERROR})
    key = (region, kind, keyword, tone, cafe_first)
    if (hit := cached(key)) is not None:
        return JSONResponse(hit)
    try:
        total, items = fetch_places(region, kind, keyword)
    except PlaceApiError as error:
        logger.warning("장소 데이터 API 실패: %s", error)
        return JSONResponse(status_code=502, content={"items": [], "error": PLACE_ERROR})

    if not items:
        return JSONResponse({"total": total, "items": []})
    notices = []
    if cafe_first:
        # 받아 온 장소 전체의 카페 수로 줄 세운 뒤 상한까지 고른다.
        complete = add_nearby_cafes(items)
        items = cafes_first(items)[:MAX_PLACES]
    else:
        items = items[:MAX_PLACES]
        complete = add_nearby_cafes(items)
    if not complete:
        missing_all = all(place["nearby_cafes"] is None for place in items)
        notices.append(f"{'' if missing_all else '일부 장소의 '}주변 카페 수를 받지 못했습니다.")
        if cafe_first:
            notices.append(CAFE_ORDER_NOTICE)
    if reason_notice := add_reasons(items, tone, PLACE_TYPES[kind]):
        notices.append(reason_notice)
    body = {"total": total, "items": items}
    if notices:
        body["notice"] = " ".join(notices)
    else:
        remember(key, body)  # 안내 없이 다 받은 결과만 다시 쓴다
    return JSONResponse(body)


# /api/ 경로가 먼저 맞춰지고, 나머지 주소는 frontend/ 의 파일로 응답한다.
app.frontend("/", directory="frontend")
