"""배포 주소는 누구나 열 수 있어서 외부 API 와 LLM 호출 수를 묶는다.

값은 서버 인스턴스의 메모리에만 있다. Vercel 이 인스턴스를 여러 개 띄우면
상한도 인스턴스마다 따로 센다.
"""

import time
from datetime import date

CACHE_SECONDS = 600  # 같은 조건의 결과를 다시 쓰는 시간
DAILY_LIMITS = {"tourapi": 800, "llm": 200}  # 인스턴스 하나가 하루에 부르는 최대 횟수

_cache: dict[tuple, tuple[float, dict]] = {}
_usage = {"day": date.today(), "counts": dict.fromkeys(DAILY_LIMITS, 0)}


def cached(key: tuple) -> dict | None:
    hit = _cache.get(key)
    if hit and time.monotonic() - hit[0] < CACHE_SECONDS:
        return hit[1]
    return None


def remember(key: tuple, value: dict) -> None:
    _cache[key] = (time.monotonic(), value)


def take_call(name: str) -> bool:
    """오늘 상한 안이면 한 번을 쓰고 True, 다 썼으면 False."""
    today = date.today()
    if _usage["day"] != today:
        _usage.update(day=today, counts=dict.fromkeys(DAILY_LIMITS, 0))
    if _usage["counts"][name] >= DAILY_LIMITS[name]:
        return False
    _usage["counts"][name] += 1
    return True
