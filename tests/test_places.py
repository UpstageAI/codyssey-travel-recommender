import pytest
from fastapi.testclient import TestClient

from app import app
from core.places import PlaceApiError, parse_places


def ok(items, total):
    return {
        "response": {
            "header": {"resultCode": "0000", "resultMsg": "OK"},
            "body": {"items": items, "totalCount": total},
        }
    }


ROW = {"contentid": "1", "title": "민주공원", "addr1": "부산광역시 중구", "addr2": "영주동"}


def test_rows_become_places_with_name_and_address():
    total, places = parse_places(200, ok({"item": [ROW]}, 357))
    assert total == 357
    assert places[0]["name"] == "민주공원"
    assert places[0]["address"] == "부산광역시 중구 영주동"


def test_zero_results_are_an_empty_list():
    assert parse_places(200, ok("", 0)) == (0, [])


def test_single_row_object_is_one_place():
    assert len(parse_places(200, ok({"item": ROW}, 1))[1]) == 1


KEY_ERROR = {
    "OpenAPI_ServiceResponse": {"cmmMsgHeader": {"errMsg": "SERVICE_KEY_IS_NOT_REGISTERED_ERROR"}}
}
PARAM_ERROR = {
    "response": {"header": {"resultCode": "10", "resultMsg": "INVALID_REQUEST_PARAMETER"}}
}


@pytest.mark.parametrize(
    ("status", "payload"),
    [(403, KEY_ERROR), (200, PARAM_ERROR), (200, "<OpenAPI_ServiceResponse>")],
)
def test_error_responses_raise(status, payload):
    with pytest.raises(PlaceApiError):
        parse_places(status, payload)


def test_unknown_region_is_rejected():
    response = TestClient(app).get("/api/places", params={"region": "99", "kind": "12"})
    assert response.status_code == 400


def test_place_api_failure_returns_error_message(monkeypatch):
    monkeypatch.delenv("TOURAPI_SERVICE_KEY", raising=False)
    response = TestClient(app).get("/api/places", params={"region": "26", "kind": "12"})
    assert response.status_code == 502
    assert response.json()["items"] == []
    assert "불러오지 못했습니다" in response.json()["error"]
