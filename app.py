import logging

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse

from core.places import PLACE_TYPES, REGIONS, PlaceApiError, fetch_places

load_dotenv()  # 내 컴퓨터에서는 .env 에서, 배포에서는 Vercel 환경변수에서 키를 읽는다
logger = logging.getLogger("today-where")

app = FastAPI(title="오늘 어디 가지")

PLACE_ERROR = "장소 정보를 불러오지 못했습니다. 잠시 뒤 다시 시도해 주세요."


@app.get("/api/ping")
def ping() -> dict:
    return {"status": "ok"}


@app.get("/api/places")
def places(region: str, kind: str, keyword: str = "") -> JSONResponse:
    keyword = keyword.strip()[:20]
    if region not in REGIONS or kind not in PLACE_TYPES:
        raise HTTPException(status_code=400, detail="지역이나 장소 종류 값이 올바르지 않습니다.")
    try:
        total, items = fetch_places(region, kind, keyword)
    except PlaceApiError as error:
        logger.warning("장소 데이터 API 실패: %s", error)
        return JSONResponse(status_code=502, content={"items": [], "error": PLACE_ERROR})
    return JSONResponse({"total": total, "items": items})


# /api/ 경로가 먼저 맞춰지고, 나머지 주소는 frontend/ 의 파일로 응답한다.
app.frontend("/", directory="frontend")
