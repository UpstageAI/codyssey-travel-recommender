# 오늘 어디 가지

지역과 장소 종류를 고르면 가 볼 만한 곳과 장소별 추천 이유를 보여 주는 웹 서비스다. 장소 이름과 주소는 한국관광공사 TourAPI 에서 받고, LLM 은 장소마다 추천 이유 한 문장만 쓴다.

- 배포 주소: https://codyssey-travel-recommender.vercel.app
- 사용한 LLM 모델: Upstage `solar-pro4`
- 기획: [기획서.md](기획서.md) · 만들며 고친 것과 막힌 것: [제작검증기록.md](제작검증기록.md)

## 사용 방법

1. 배포 주소에 접속한다.
2. 지역과 장소 종류를 고른다. "이름에 든 말"(예: 공원, 시장)과 "근처 카페가 많은 곳 먼저" 는 고르지 않아도 된다.
3. 추천 이유의 말투를 "다정하게" 와 "짧게" 가운데 하나 고르고 "찾기" 를 누른다.
4. 장소 이름 · 주소 · 주변 카페 수 · 추천 이유가 최대 8곳까지 나온다. 고른 조건은 주소 뒤(`?region=26&kind=12…`)에 남아 그 주소를 그대로 공유할 수 있다.

| 화면 | 그림 |
| --- | --- |
| 첫 화면 | [docs/screens/home.png](docs/screens/home.png) |
| 부산 관광지, 다정하게 | [docs/screens/results-friendly.png](docs/screens/results-friendly.png) |
| 부산 관광지, 짧게, 카페 많은 곳 먼저 | [docs/screens/results-guide-cafe.png](docs/screens/results-guide-cafe.png) |
| 결과 0건(세종 관광지 "바다") | [docs/screens/zero.png](docs/screens/zero.png) |
| 장소 데이터 API 실패(내 컴퓨터에서 키를 틀리게 넣음) | [docs/screens/place-api-fail.png](docs/screens/place-api-fail.png) |
| LLM 실패(내 컴퓨터에서 LLM 키를 비움) | [docs/screens/llm-fail.png](docs/screens/llm-fail.png) |

## 환경변수

값은 저장소에 적지 않는다. 배포에서는 Vercel 프로젝트의 Environment Variables 에, 내 컴퓨터에서는 `.env` 파일에 넣는다(`.env.example` 을 복사해 값을 채움, `.env` 는 `.gitignore` 로 커밋되지 않음).

| 이름 | 쓰는 파일 | 받는 곳 |
| --- | --- | --- |
| `TOURAPI_SERVICE_KEY` | `core/places.py` | 공공데이터포털 "한국관광공사_국문 관광정보 서비스_GW" 활용신청 뒤 일반 인증키(Decoding) |
| `UPSTAGE_API_KEY` | `core/reasons.py` | Upstage 콘솔의 API 키 |
| `KAKAO_REST_API_KEY` | `core/nearby.py` | 카카오 디벨로퍼스 앱의 REST API 키 |

## 호출 제한

배포 주소는 누구나 열 수 있어서 외부 API 와 LLM 호출 수를 묶어 두었다(`core/limits.py`).

- 같은 조건의 결과(안내 없이 다 받은 것)는 10분 동안 서버 메모리에 두고 다시 쓴다. 프롬프트를 고친 뒤 바로 확인하려면 서버를 다시 띄운다.
- 하루 상한은 서버 인스턴스 하나에 TourAPI 800회, LLM 200회다. TourAPI 상한을 넘으면 장소 실패 안내가, LLM 상한을 넘으면 장소 목록과 "추천 이유를 불러오지 못했습니다" 안내가 나온다.
- 값이 서버 인스턴스의 메모리에 있어서, Vercel 이 인스턴스를 여럿 띄우면 상한도 인스턴스마다 따로 센다.

## 요청이 흐르는 길

```mermaid
flowchart LR
  B["브라우저<br>frontend/script.js"] -- "GET /api/options · /api/places" --> S["서버 app.py"]
  S -- "키를 붙여 호출" --> T["TourAPI<br>core/places.py"]
  S -- "키를 붙여 호출" --> K["카카오 로컬<br>core/nearby.py"]
  S -- "장소 목록 한 번에" --> L["Solar LLM<br>core/reasons.py + prompts/reason.txt"]
  S -- "JSON(items · notice · error)" --> B
```

화면 코드는 같은 주소의 `/api/` 경로(`/api/options` · `/api/places`)만 부른다. 외부 API 주소와 키는 서버 코드에만 있다.

## 배포

Vercel(Hobby)에 FastAPI 앱으로 올렸다. `app.py` 의 `app` 을 Vercel 이 찾고, `app.frontend("/", directory="frontend")` 로 화면 파일을 같은 주소에서 낸다.

1. `npx vercel@latest link` 로 Vercel 프로젝트를 만들고 이 폴더와 잇는다. 프레임워크는 FastAPI 로 잡힌다.
2. `npx vercel@latest env add <이름> production` 으로 위 세 이름을 넣는다(대시보드 Settings → Environment Variables 도 같다).
3. `npx vercel@latest deploy --prod` 로 배포한다.

이 저장소는 커밋 작성자 메일(GitHub noreply)이 Vercel 계정과 이어지지 않아 3번이 막혀(`TEAM_ACCESS_REQUIRED`), 커밋한 파일만 꺼낸 사본(`git archive HEAD`)을 같은 프로젝트에 배포했다(제작 검증 기록 막힌 지점 2).

GitHub 저장소를 Vercel 에 연결해 `main` 에 올릴 때마다 배포되게 하는 것은 아직 못 했다. Vercel 계정의 GitHub 연결이 무효라 계정 본인 확인을 다시 해야 한다(제작 검증 기록 막힌 지점 1). 연결이 되면 대시보드 Settings → Git 에서 이 저장소를 고른다.

## 내 컴퓨터에서 실행

- Python 3.12(Vercel Python 런타임의 기본 판). `uvicorn` · `fastapi` 가 3.11 이상을 요구한다
- 새 Ubuntu 22.04 에서 준비: `apt-get update && apt-get install -y curl git` (root 가 아니면 앞에 `sudo`)
- uv 설치: `curl -LsSf https://astral.sh/uv/install.sh | sh` 뒤 `source $HOME/.local/bin/env`. 첫 `uv sync` 가 `.python-version` 의 Python 3.12 를 내려받는다
- 아래 명령은 모두 이 저장소 맨 위 폴더에서 친다
- `requirements.txt` 는 `uv.lock` 에서 `uv export` 로 만든 같은 목록이다(pip 로 설치하거나 다른 배포 서비스에 올릴 때 씀)

uv:

```bash
cp .env.example .env   # 값을 채운다
uv sync
uv run uvicorn app:app --port 8080
```

pip(Python 3.12 가 있을 때. Ubuntu 22.04 는 `python3.12` · `python3.12-venv` 를 deadsnakes PPA 로 설치):

```bash
cp .env.example .env   # 값을 채운다
python3.12 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
uvicorn app:app --port 8080
```

브라우저에서 `http://127.0.0.1:8080` 을 연다. `http://127.0.0.1:8080/api/ping` 은 `{"status":"ok"}` 를 돌려준다.

## 폴더 구성

| 경로 | 내용 |
| --- | --- |
| `frontend/index.html` · `style.css` · `script.js` | 화면. 조건 입력, 기다림 · 0건 · 실패 안내, 결과 목록 |
| `app.py` | 서버. `/api/ping` · `/api/options` · `/api/places`, 장소 수 상한(8곳), 화면 파일 내기 |
| `core/places.py` | TourAPI 호출과 응답 해석(실패 · 0건 판정) |
| `core/reasons.py` | 프롬프트 파일 읽기, LLM 한 번 호출, 실패 때 목록 유지 |
| `core/nearby.py` | 카카오 로컬 API 로 주변 카페 수 세기, 카페 많은 순 정렬 |
| `core/limits.py` | 결과 다시 쓰기(10분)와 TourAPI · LLM 하루 상한 |
| `prompts/reason.txt` | 추천 이유 프롬프트(`{tone}` · `{kind}` · `{places}` 자리) |
| `tests/` | 핵심 로직 시험 |
| `docs/screens/` | 화면 캡처 |
| `기획서.md` · `제작검증기록.md` | 기획서, 제작 검증 기록 |

## 테스트

```bash
uv run pytest -q
uvx ruff check .   # 코드 검사(설정은 pyproject.toml)
```

## 데이터 출처

- 장소 이름 · 주소: 한국관광공사 TourAPI(국문 관광정보 서비스 GW). 화면 아래에 출처를 적었다. 장소 사진과 소개 글은 장소마다 저작권 유형이 달라 쓰지 않는다.
- 주변 카페 수: 카카오 로컬 API(카테고리로 장소 검색).
