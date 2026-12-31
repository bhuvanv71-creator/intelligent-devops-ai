import os

# Dummy credentials are used only inside the test process.
os.environ["ADMIN_API_KEY"] = "test-admin-key"
os.environ["OPERATOR_API_KEY"] = "test-operator-key"
os.environ["VIEWER_API_KEY"] = "test-viewer-key"
os.environ["MONITORING_API_KEY"] = "test-service-key"

import app as app_module
from fastapi.testclient import TestClient

client = TestClient(app_module.app)

ADMIN = {"X-API-Key": "test-admin-key"}
OPERATOR = {"X-API-Key": "test-operator-key"}
VIEWER = {"X-API-Key": "test-viewer-key"}
SERVICE = {"X-API-Key": "test-service-key"}


def test_health_is_public():
    response = client.get("/health")
    assert response.status_code == 200


def test_recovery_requests_allow_authenticated_human_roles():
    for headers in [ADMIN, OPERATOR, VIEWER]:
        response = client.get("/recovery/requests", headers=headers)
        assert response.status_code == 200


def test_recovery_requests_reject_missing_key():
    response = client.get("/recovery/requests")
    assert response.status_code == 401


def test_ai_analyze_requires_operator_or_higher(monkeypatch):
    monkeypatch.setattr(
        app_module,
        "analyze_incident",
        lambda incident_data: {"summary": "Mock AI analysis"}
    )
    monkeypatch.setattr(
        app_module,
        "save_incident",
        lambda incident_data, result: None
    )

    payload = {"incident": "SecurityTest"}

    admin_response = client.post("/ai/analyze", json=payload, headers=ADMIN)
    operator_response = client.post("/ai/analyze", json=payload, headers=OPERATOR)
    viewer_response = client.post("/ai/analyze", json=payload, headers=VIEWER)

    assert admin_response.status_code == 200
    assert operator_response.status_code == 200
    assert viewer_response.status_code == 403



def test_ai_analyze_hides_internal_exception_details(monkeypatch):
    secret = "SECRET_INTERNAL_DETAIL"

    def fail_analysis(incident_data):
        raise RuntimeError(secret)

    monkeypatch.setattr(app_module, "analyze_incident", fail_analysis)

    response = client.post(
        "/ai/analyze",
        json={"incident": "SecurityTest"},
        headers=OPERATOR
    )

    assert response.status_code == 503
    assert response.json()["detail"] == "AI analysis is temporarily unavailable"
    assert secret not in response.text


def test_ai_recommendation_hides_internal_exception_details(monkeypatch):
    secret = "SECRET_INTERNAL_DETAIL"

    def fail_recommendation(incident_data):
        raise RuntimeError(secret)

    monkeypatch.setattr(
        app_module,
        "recommend_recovery_action",
        fail_recommendation
    )

    response = client.post(
        "/ai/recommend-recovery",
        json={"incident": "SecurityTest"},
        headers=SERVICE
    )

    assert response.status_code == 503
    assert response.json()["detail"] == (
        "AI recovery recommendation is temporarily unavailable"
    )
    assert secret not in response.text

def test_recommend_recovery_requires_service_identity(monkeypatch):
    monkeypatch.setattr(
        app_module,
        "recommend_recovery_action",
        lambda incident_data: {
            "recommended_action": "no_action",
            "reason": "Mock security test recommendation"
        }
    )

    payload = {"incident": "SecurityTest"}

    service_response = client.post(
        "/ai/recommend-recovery",
        json=payload,
        headers=SERVICE
    )
    admin_response = client.post(
        "/ai/recommend-recovery",
        json=payload,
        headers=ADMIN
    )
    missing_key_response = client.post(
        "/ai/recommend-recovery",
        json=payload
    )

    assert service_response.status_code == 200
    assert service_response.json()["approval_required"] is False
    assert service_response.json()["recovery_request"] is None
    assert admin_response.status_code == 403
    assert missing_key_response.status_code == 401


def test_approval_rejects_non_admin_before_docker():
    for headers in [OPERATOR, VIEWER, SERVICE]:
        response = client.post(
            "/recovery/approve/security-test-nonexistent-id",
            headers=headers
        )
        assert response.status_code == 403


def test_rejection_rejects_non_admin():
    for headers in [OPERATOR, VIEWER, SERVICE]:
        response = client.post(
            "/recovery/reject/security-test-nonexistent-id",
            headers=headers
        )
        assert response.status_code == 403


def test_invalid_api_key_is_rejected():
    invalid_headers = {"X-API-Key": "invalid-test-key"}

    requests_response = client.get(
        "/recovery/requests",
        headers=invalid_headers
    )
    incidents_response = client.get(
        "/incidents",
        headers=invalid_headers
    )

    assert requests_response.status_code == 401
    assert incidents_response.status_code == 401


def test_service_identity_cannot_access_human_endpoints():
    for endpoint in ["/recovery/requests", "/incidents"]:
        response = client.get(endpoint, headers=SERVICE)
        assert response.status_code == 403


def test_incident_history_response_structure(monkeypatch):
    mock_records = [
        {"incident": "SecurityTest", "status": "resolved"}
    ]

    monkeypatch.setattr(
        app_module,
        "get_incidents",
        lambda: mock_records
    )

    response = client.get("/incidents", headers=VIEWER)

    assert response.status_code == 200
    assert response.json()["total_incidents"] == 1
    assert response.json()["incidents"] == mock_records


def test_recovery_history_response_structure(monkeypatch):
    mock_records = [
        {
            "request_id": "mock-request-001",
            "status": "pending_approval",
            "proposed_action": "restore_application"
        }
    ]

    monkeypatch.setattr(
        app_module,
        "get_recovery_requests",
        lambda: mock_records
    )

    response = client.get("/recovery/requests", headers=VIEWER)

    assert response.status_code == 200
    assert response.json()["total_requests"] == 1
    assert response.json()["requests"] == mock_records


def test_operator_can_create_recovery_request_safely(monkeypatch):
    calls = []

    def mock_create(incident, action):
        calls.append((incident, action))
        return {
            "request_id": "mock-request-002",
            "incident": incident,
            "proposed_action": action,
            "status": "pending_approval"
        }

    monkeypatch.setattr(
        app_module,
        "create_recovery_request",
        mock_create
    )

    payload = {
        "incident": "SecurityTest",
        "proposed_action": "restore_application"
    }

    response = client.post(
        "/recovery/request",
        json=payload,
        headers=OPERATOR
    )

    assert response.status_code == 200
    assert response.json()["recovery_request"]["status"] == "pending_approval"
    assert calls == [("SecurityTest", "restore_application")]


def test_viewer_cannot_create_recovery_request():
    payload = {
        "incident": "SecurityTest",
        "proposed_action": "restore_application"
    }

    response = client.post(
        "/recovery/request",
        json=payload,
        headers=VIEWER
    )

    assert response.status_code == 403


def test_unsupported_recovery_action_is_rejected():
    payload = {
        "incident": "SecurityTest",
        "proposed_action": "delete_database"
    }

    response = client.post(
        "/recovery/request",
        json=payload,
        headers=OPERATOR
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Unsupported recovery action"

def test_admin_approval_of_missing_request_returns_404(monkeypatch):
    monkeypatch.setattr(
        app_module,
        "get_recovery_requests",
        lambda: []
    )

    def docker_must_not_run(*args, **kwargs):
        raise AssertionError("Docker must not run in this test")

    monkeypatch.setattr(
        app_module.subprocess,
        "run",
        docker_must_not_run
    )

    response = client.post(
        "/recovery/approve/mock-missing-request",
        headers=ADMIN
    )

    assert response.status_code == 404


def test_admin_cannot_approve_processed_request(monkeypatch):
    monkeypatch.setattr(
        app_module,
        "get_recovery_requests",
        lambda: [{
            "request_id": "mock-processed",
            "status": "approved",
            "proposed_action": "restore_application"
        }]
    )

    def docker_must_not_run(*args, **kwargs):
        raise AssertionError("Docker must not run for processed requests")

    monkeypatch.setattr(
        app_module.subprocess,
        "run",
        docker_must_not_run
    )

    response = client.post(
        "/recovery/approve/mock-processed",
        headers=ADMIN
    )

    assert response.status_code == 400


def test_admin_cannot_approve_unsupported_action(monkeypatch):
    monkeypatch.setattr(
        app_module,
        "get_recovery_requests",
        lambda: [{
            "request_id": "mock-unsupported",
            "status": "pending_approval",
            "proposed_action": "delete_database"
        }]
    )

    def docker_must_not_run(*args, **kwargs):
        raise AssertionError("Docker must not run for unsupported actions")

    monkeypatch.setattr(
        app_module.subprocess,
        "run",
        docker_must_not_run
    )

    response = client.post(
        "/recovery/approve/mock-unsupported",
        headers=ADMIN
    )

    assert response.status_code == 400


def test_admin_rejection_of_missing_request_returns_400(monkeypatch):
    def mock_update(request_id, status):
        raise ValueError("Mock recovery request not found")

    monkeypatch.setattr(
        app_module,
        "update_recovery_request",
        mock_update
    )

    response = client.post(
        "/recovery/reject/mock-missing-request",
        headers=ADMIN
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Mock recovery request not found"


def test_admin_can_reject_request_safely(monkeypatch):
    calls = []

    def mock_update(request_id, status):
        calls.append((request_id, status))
        return {"status": "rejected"}

    monkeypatch.setattr(
        app_module,
        "update_recovery_request",
        mock_update
    )

    response = client.post(
        "/recovery/reject/mock-pending-request",
        headers=ADMIN
    )

    assert response.status_code == 200
    assert response.json()["status"] == "rejected"
    assert calls == [("mock-pending-request", "rejected")]


def test_invalid_recovery_request_body_is_rejected(monkeypatch):
    calls = []

    def mock_create(incident, action):
        calls.append((incident, action))
        return {}

    monkeypatch.setattr(
        app_module,
        "create_recovery_request",
        mock_create
    )

    response = client.post(
        "/recovery/request",
        json={"incident": "SecurityTest"},
        headers=OPERATOR
    )

    assert response.status_code == 422
    assert calls == []

# Phase 3.2: API input validation tests

def test_incident_name_cannot_be_empty():
    response = client.post(
        "/ai/analyze",
        json={"incident": "   "},
        headers=OPERATOR
    )
    assert response.status_code == 422


def test_incident_name_length_is_limited():
    response = client.post(
        "/ai/analyze",
        json={"incident": "A" * 201},
        headers=OPERATOR
    )
    assert response.status_code == 422


def test_logs_length_is_limited():
    response = client.post(
        "/ai/analyze",
        json={"incident": "SecurityTest", "logs": "L" * 10001},
        headers=OPERATOR
    )
    assert response.status_code == 422


def test_metrics_length_is_limited():
    response = client.post(
        "/ai/analyze",
        json={"incident": "SecurityTest", "metrics": "M" * 5001},
        headers=OPERATOR
    )
    assert response.status_code == 422


def test_alert_status_length_is_limited():
    response = client.post(
        "/ai/recommend-recovery",
        json={"incident": "SecurityTest", "alert_status": "A" * 31},
        headers=SERVICE
    )
    assert response.status_code == 422


def test_recovery_action_length_is_limited():
    response = client.post(
        "/recovery/request",
        json={
            "incident": "SecurityTest",
            "proposed_action": "A" * 101
        },
        headers=OPERATOR
    )
    assert response.status_code == 422
import asyncio

from starlette.responses import Response
from security.api_protection import RequestSizeLimitMiddleware, RateLimitMiddleware


def test_oversized_request_is_rejected():
    response = client.post(
        "/ai/analyze",
        content=b"A" * (1_048_577),
        headers=OPERATOR
    )

    assert response.status_code == 413
    assert "1 MB limit" in response.json()["detail"]


def test_chunked_oversized_request_without_content_length_is_rejected():
    async def run_test():
        response_messages = []
        request_body = b"A" * (1_048_577)
        receive_count = 0
        downstream_called = False

        async def receive():
            nonlocal receive_count
            receive_count += 1

            return {
                "type": "http.request",
                "body": request_body if receive_count == 1 else b"",
                "more_body": False
            }

        async def send(message):
            response_messages.append(message)

        async def downstream(scope, receive, send):
            nonlocal downstream_called
            downstream_called = True

        middleware = RequestSizeLimitMiddleware(downstream)

        scope = {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": "POST",
            "scheme": "http",
            "path": "/ai/analyze",
            "raw_path": b"/ai/analyze",
            "query_string": b"",
            "headers": [],
            "client": ("127.0.0.1", 12345),
            "server": ("testserver", 80)
        }

        await middleware(scope, receive, send)

        status_messages = [
            message for message in response_messages
            if message["type"] == "http.response.start"
        ]

        assert status_messages[0]["status"] == 413
        assert downstream_called is False

    asyncio.run(run_test())


async def run_rate_limit_request(middleware, path, client_ip):
    messages = []

    async def receive():
        return {
            "type": "http.request",
            "body": b"",
            "more_body": False
        }

    async def send(message):
        messages.append(message)

    async def downstream(scope, receive, send):
        response = Response(status_code=204)
        await response(scope, receive, send)

    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "GET",
        "scheme": "http",
        "path": path,
        "raw_path": path.encode(),
        "query_string": b"",
        "headers": [],
        "client": (client_ip, 12345),
        "server": ("testserver", 80)
    }

    await middleware(scope, receive, send)

    start = next(
        message for message in messages
        if message["type"] == "http.response.start"
    )

    return start["status"], dict(start.get("headers", []))


def test_rate_limit_blocks_excess_requests():
    async def run_test():
        async def downstream(scope, receive, send):
            response = Response(status_code=204)
            await response(scope, receive, send)

        middleware = RateLimitMiddleware(downstream)

        for _ in range(120):
            status, _ = await run_rate_limit_request(
                middleware, "/test", "192.0.2.1"
            )
            assert status == 204

        status, headers = await run_rate_limit_request(
            middleware, "/test", "192.0.2.1"
        )

        assert status == 429
        assert b"retry-after" in headers
        assert int(headers[b"retry-after"]) > 0

    asyncio.run(run_test())


def test_rate_limit_is_independent_per_client_ip():
    async def run_test():
        async def downstream(scope, receive, send):
            response = Response(status_code=204)
            await response(scope, receive, send)

        middleware = RateLimitMiddleware(downstream)

        for _ in range(120):
            status, _ = await run_rate_limit_request(
                middleware, "/test", "192.0.2.1"
            )
            assert status == 204

        status, _ = await run_rate_limit_request(
            middleware, "/test", "192.0.2.2"
        )

        assert status == 204

    asyncio.run(run_test())


def test_health_endpoint_is_exempt_from_rate_limiting():
    async def run_test():
        async def downstream(scope, receive, send):
            response = Response(status_code=204)
            await response(scope, receive, send)

        middleware = RateLimitMiddleware(downstream)

        for _ in range(130):
            status, _ = await run_rate_limit_request(
                middleware, "/health", "192.0.2.3"
            )
            assert status == 204

        assert "192.0.2.3" not in middleware.clients

        status, _ = await run_rate_limit_request(
            middleware, "/test", "192.0.2.3"
        )
        assert status == 204

    asyncio.run(run_test())
