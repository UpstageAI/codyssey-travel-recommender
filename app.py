from fastapi import FastAPI

app = FastAPI(title="오늘 어디 가지")


@app.get("/api/ping")
def ping() -> dict:
    return {"status": "ok"}


# /api/ 경로가 먼저 맞춰지고, 나머지 주소는 frontend/ 의 파일로 응답한다.
app.frontend("/", directory="frontend")
