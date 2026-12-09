"""Backend integration and validation tests for Coaching Enquiry & Status Tracker."""

import base64
from collections.abc import Generator
import json
from pathlib import Path
import sqlite3
from typing import Any

from fastapi.testclient import TestClient
import httpx
import pytest

from app.config import Settings
from app.database import TursoDatabaseError, TursoExecutor
from app.main import create_app


def _decode_arg(arg: dict[str, Any]) -> Any:
    arg_type = arg.get("type")
    if arg_type == "null":
        return None
    if arg_type == "integer":
        return int(arg["value"])
    if arg_type == "float":
        return float(arg["value"])
    if arg_type == "text":
        return str(arg["value"])
    if arg_type == "blob":
        return base64.b64decode(arg["base64"])
    return arg.get("value")


def _encode_cell(value: Any) -> dict[str, Any]:
    if value is None:
        return {"type": "null"}
    if isinstance(value, bool):
        return {"type": "integer", "value": "1" if value else "0"}
    if isinstance(value, int):
        return {"type": "integer", "value": str(value)}
    if isinstance(value, float):
        return {"type": "float", "value": value}
    if isinstance(value, bytes):
        return {"type": "blob", "base64": base64.b64encode(value).decode("ascii")}
    return {"type": "text", "value": str(value)}


class FakeTursoTransport(httpx.BaseTransport):
    """In-memory Hrana v2 /v2/pipeline simulator so tests never create local DB files."""

    def __init__(self, expected_token: str = "test-turso-token") -> None:
        self.expected_token = expected_token
        self.conn = sqlite3.connect(":memory:", check_same_thread=False)

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        if request.url.path != "/v2/pipeline":
            return httpx.Response(404, json={"error": "not found"})
        if request.headers.get("Authorization") != f"Bearer {self.expected_token}":
            return httpx.Response(401, json={"error": "unauthorized"})

        payload = json.loads(request.content.decode("utf-8"))
        results: list[dict[str, Any]] = []
        for item in payload.get("requests", []):
            req_type = item.get("type")
            if req_type == "close":
                results.append({"type": "ok", "response": {"type": "close"}})
                continue
            if req_type != "execute":
                results.append({"type": "error", "error": {"message": f"Unsupported: {req_type}"}})
                continue

            stmt = item["stmt"]
            sql = stmt["sql"]
            params = tuple(_decode_arg(arg) for arg in stmt.get("args", []))
            try:
                cursor = self.conn.execute(sql, params)
                cols = [{"name": col[0]} for col in (cursor.description or ())]
                rows = [
                    [_encode_cell(cell) for cell in row]
                    for row in (cursor.fetchall() if cursor.description else [])
                ]
                if self.conn.in_transaction:
                    self.conn.commit()
                results.append(
                    {
                        "type": "ok",
                        "response": {
                            "type": "execute",
                            "result": {
                                "cols": cols,
                                "rows": rows,
                                "affected_row_count": max(cursor.rowcount, 0),
                                "last_insert_rowid": (
                                    str(cursor.lastrowid) if cursor.lastrowid is not None else None
                                ),
                            },
                        },
                    }
                )
            except sqlite3.Error as exc:
                results.append({"type": "error", "error": {"message": str(exc)}})

        return httpx.Response(200, json={"results": results})

    def close(self) -> None:
        self.conn.close()


@pytest.fixture()
def client() -> Generator[TestClient, None, None]:
    """Create an isolated TestClient wired through TursoExecutor + in-memory Hrana transport."""
    transport = FakeTursoTransport()
    settings = Settings(
        _env_file=None,
        app_env="test",
        turso_database_url="libsql://test-mock.turso.io",
        turso_auth_token="test-turso-token",
        cors_origins="http://localhost:5173",
        log_level="WARNING",
    )
    app = create_app(settings=settings, turso_transport=transport)
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        transport.close()


def test_health_check(client: TestClient) -> None:
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_create_and_list_enquiries(client: TestClient) -> None:
    payload = {
        "name": "  Aarav   Sharma ",
        "email": "AARAV@Example.com",
        "phone": "+91 98765 43210",
        "city": "  Bengaluru  ",
        "course_interest": "System Design",
        "notes": "  Looking for weekend batch  ",
    }
    create_resp = client.post("/enquiries", json=payload)
    assert create_resp.status_code == 201
    created = create_resp.json()
    assert create_resp.headers["location"] == f"/enquiries/{created['id']}"
    assert created["name"] == "Aarav Sharma"
    assert created["email"] == "aarav@example.com"
    assert created["phone"] == "+91 98765 43210"
    assert created["city"] == "Bengaluru"
    assert created["course_interest"] == "System Design"
    assert created["notes"] == "Looking for weekend batch"
    assert created["status"] == "new"

    list_resp = client.get("/enquiries")
    assert list_resp.status_code == 200
    data = list_resp.json()
    assert data["total"] == 1
    assert len(data["items"]) == 1
    assert data["items"][0]["id"] == created["id"]


def test_blank_optional_fields_normalize_to_none(client: TestClient) -> None:
    resp = client.post(
        "/enquiries",
        json={
            "name": "Priya Nair",
            "email": "priya@example.com",
            "phone": "9876543210",
            "city": "Kochi",
            "course_interest": "   ",
            "notes": "",
        },
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["course_interest"] is None
    assert body["notes"] is None


def test_filter_by_status_and_city_and_empty_params(client: TestClient) -> None:
    first = client.post(
        "/enquiries",
        json={
            "name": "Rohan Verma",
            "email": "rohan@example.com",
            "phone": "9811111111",
            "city": "New Delhi",
        },
    ).json()
    second = client.post(
        "/enquiries",
        json={
            "name": "Meera Iyer",
            "email": "meera@example.com",
            "phone": "9822222222",
            "city": "Pune",
        },
    ).json()

    patch_resp = client.patch(
        f"/enquiries/{second['id']}/status",
        json={"status": "demo_booked"},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["status"] == "demo_booked"

    unfiltered = client.get("/enquiries?status=&city=%20%20")
    assert unfiltered.status_code == 200
    assert unfiltered.json()["total"] == 2

    by_status = client.get("/enquiries", params={"status": "demo_booked"})
    assert by_status.status_code == 200
    assert [item["id"] for item in by_status.json()["items"]] == [second["id"]]

    by_city = client.get("/enquiries", params={"city": "delhi"})
    assert by_city.status_code == 200
    assert [item["id"] for item in by_city.json()["items"]] == [first["id"]]

    wildcard_search = client.get("/enquiries", params={"city": "%"})
    assert wildcard_search.status_code == 200
    assert wildcard_search.json()["total"] == 0

    combined = client.get("/enquiries", params={"status": "new", "city": "Pune"})
    assert combined.status_code == 200
    assert combined.json()["total"] == 0


def test_status_lifecycle_and_timestamps(client: TestClient) -> None:
    created = client.post(
        "/enquiries",
        json={
            "name": "Kabir Mehta",
            "email": "kabir@example.com",
            "phone": "+91-99887-76655",
            "city": "Mumbai",
        },
    ).json()

    for next_status in ["contacted", "demo_booked", "closed", "lost"]:
        resp = client.patch(
            f"/enquiries/{created['id']}/status",
            json={"status": next_status},
        )
        assert resp.status_code == 200
        updated = resp.json()
        assert updated["status"] == next_status
        assert updated["updated_at"] >= created["updated_at"]


def test_validation_errors_return_clean_json(client: TestClient) -> None:
    resp = client.post(
        "/enquiries",
        json={
            "name": "123",
            "email": "not-an-email",
            "phone": "12",
            "city": "!!",
            "unexpected_field": "oops",
        },
    )
    assert resp.status_code == 422
    body = resp.json()
    assert body["error"]["code"] == "VALIDATION_ERROR"
    assert body["error"]["message"] == "Request validation failed"
    fields = {detail["field"] for detail in body["error"]["details"]}
    assert {"name", "email", "phone", "city", "unexpected_field"}.issubset(fields)


def test_malformed_json_returns_clean_422_error(client: TestClient) -> None:
    resp = client.post(
        "/enquiries",
        content="{bad json",
        headers={"Content-Type": "application/json"},
    )
    assert resp.status_code == 422
    body = resp.json()
    assert body["error"]["code"] == "VALIDATION_ERROR"
    assert body["error"]["details"][0]["field"] == "body"


def test_invalid_status_query_and_patch_return_422(client: TestClient) -> None:
    query_resp = client.get("/enquiries", params={"status": "archived"})
    assert query_resp.status_code == 422
    assert query_resp.json()["error"]["code"] == "VALIDATION_ERROR"

    created = client.post(
        "/enquiries",
        json={
            "name": "Ananya Roy",
            "email": "ananya@example.com",
            "phone": "9876543211",
            "city": "Kolkata",
        },
    ).json()

    patch_resp = client.patch(
        f"/enquiries/{created['id']}/status",
        json={"status": "pending"},
    )
    assert patch_resp.status_code == 422
    assert patch_resp.json()["error"]["code"] == "VALIDATION_ERROR"


def test_patch_missing_enquiry_returns_404_json_error(client: TestClient) -> None:
    resp = client.patch("/enquiries/999/status", json={"status": "contacted"})
    assert resp.status_code == 404
    assert resp.json() == {
        "error": {
            "code": "ENQUIRY_NOT_FOUND",
            "message": "Enquiry with id 999 was not found",
        }
    }


def test_unknown_route_and_invalid_path_id_return_clean_json(client: TestClient) -> None:
    missing_route = client.get("/does-not-exist")
    assert missing_route.status_code == 404
    assert missing_route.json()["error"]["code"] == "NOT_FOUND"

    invalid_id = client.patch("/enquiries/0/status", json={"status": "contacted"})
    assert invalid_id.status_code == 422
    assert invalid_id.json()["error"]["code"] == "VALIDATION_ERROR"


def test_turso_settings_require_url_and_token_and_hide_secrets() -> None:
    with pytest.raises(Exception):
        Settings(_env_file=None)

    with pytest.raises(ValueError, match="TURSO_AUTH_TOKEN is required"):
        Settings(
            _env_file=None,
            turso_database_url="libsql://sample.turso.io",
            turso_auth_token="",
        )

    with pytest.raises(ValueError, match="TURSO_DATABASE_URL must start"):
        Settings(
            _env_file=None,
            turso_database_url="postgres://sample.turso.io",
            turso_auth_token="token-value",
        )

    cfg = Settings(
        _env_file=None,
        turso_database_url="libsql://sample.turso.io/",
        turso_auth_token="secret-jwt-token",
        cors_origins="https://app.onrender.com/, http://localhost:5173/",
    )
    assert cfg.turso_http_url == "https://sample.turso.io"
    assert cfg.cors_origin_list == ["https://app.onrender.com", "http://localhost:5173"]
    assert "secret-jwt-token" not in repr(cfg)


def test_turso_executor_http_and_sql_errors_do_not_leak_token() -> None:
    def auth_fail_handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"error": "unauthorized"})

    executor = TursoExecutor(
        http_url="https://sample.turso.io",
        auth_token="super-secret-jwt",
        transport=httpx.MockTransport(auth_fail_handler),
    )
    try:
        with pytest.raises(TursoDatabaseError) as exc_info:
            executor.execute("SELECT 1")
        assert "401" in str(exc_info.value)
        assert "super-secret-jwt" not in str(exc_info.value)
    finally:
        executor.close()

    transport = FakeTursoTransport(expected_token="ok-token")
    executor2 = TursoExecutor(
        http_url="https://sample.turso.io",
        auth_token="ok-token",
        transport=transport,
    )
    try:
        with pytest.raises(TursoDatabaseError):
            executor2.execute("SELECT * FROM non_existent_table")
    finally:
        executor2.close()
        transport.close()


def test_serves_built_frontend_when_frontend_dist_dir_configured(tmp_path: Path) -> None:
    dist_dir = tmp_path / "dist"
    assets_dir = dist_dir / "assets"
    assets_dir.mkdir(parents=True)
    (dist_dir / "index.html").write_text("<html><body>Coaching Tracker</body></html>", encoding="utf-8")
    (assets_dir / "app.js").write_text("console.log('ok');", encoding="utf-8")

    transport = FakeTursoTransport()
    settings = Settings(
        _env_file=None,
        app_env="test",
        turso_database_url="libsql://test-mock.turso.io",
        turso_auth_token="test-turso-token",
        frontend_dist_dir=str(dist_dir),
        log_level="WARNING",
    )
    app = create_app(settings=settings, turso_transport=transport)
    try:
        with TestClient(app) as test_client:
            index_resp = test_client.get("/")
            assert index_resp.status_code == 200
            assert "Coaching Tracker" in index_resp.text

            asset_resp = test_client.get("/assets/app.js")
            assert asset_resp.status_code == 200
            assert "console.log('ok');" in asset_resp.text

            health_resp = test_client.get("/health")
            assert health_resp.status_code == 200

            missing_resp = test_client.get("/does-not-exist")
            assert missing_resp.status_code == 404
            assert missing_resp.json()["error"]["code"] == "NOT_FOUND"
    finally:
        transport.close()
