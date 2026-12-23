import logging

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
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


@app.get("/api/ping")
def ping() -> dict:
    return {"status": "ok"}


@app.get("/api/places")
def places(
    region: str, kind: str, tone: str = "friendly", keyword: str = "", cafe_first: bool = False
) -> JSONResponse:
    keyword = keyword.strip()[:20]
    if region not in REGIONS or kind not in PLACE_TYPES or tone not in TONES:
        raise HTTPException(status_code=400, detail="조건 값이 올바르지 않습니다.")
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
    if cafe_first:
        # 받아 온 장소 전체의 카페 수로 줄 세운 뒤 상한까지 고른다.
        add_nearby_cafes(items)
        items = cafes_first(items)[:MAX_PLACES]
    else:
        items = items[:MAX_PLACES]
        add_nearby_cafes(items)
    notice = add_reasons(items, tone, PLACE_TYPES[kind])
    body = {"total": total, "items": items}
    if notice:
        body["notice"] = notice
    else:
        remember(key, body)  # 이유까지 다 받은 결과만 다시 쓴다
    return JSONResponse(body)


# /api/ 경로가 먼저 맞춰지고, 나머지 주소는 frontend/ 의 파일로 응답한다.
app.frontend("/", directory="frontend")
