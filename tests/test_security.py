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
