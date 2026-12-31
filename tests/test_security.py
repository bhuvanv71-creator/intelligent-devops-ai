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
