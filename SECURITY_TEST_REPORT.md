# Intelligent DevOps AI — Security Test Report

**Date:** 31 December 2026  
**Project version:** 1.3.0  
**Git checkpoint before report:** `67aadf7`

## 1. Purpose

This report documents role-based API authentication and authorization checks performed on the Intelligent DevOps AI application.

## 2. Role model

| Role | Access level |
|---|---|
| Viewer | Read-only access |
| Operator | Monitoring and recovery-request operations |
| Admin | Administrative and approval operations |
| Service | Monitoring-service identity for automated recommendations |

API credentials are supplied through the `X-API-Key` request header.

## 3. Test results

| Endpoint | Test | Observed result |
|---|---|---|
| `/recovery/requests` | Admin, Operator, Viewer | HTTP 200 |
| `/ai/recommend-recovery` | Service key | HTTP 200 (user-confirmed) |
| `/ai/recommend-recovery` | Admin key | HTTP 403 (user-confirmed) |
| `/ai/recommend-recovery` | No API key | HTTP 401 |
| `/ai/analyze` | Admin and Operator | HTTP 200 (user-confirmed) |
| `/ai/analyze` | Viewer | HTTP 403 (user-confirmed) |
| `/incidents` | Admin, Operator, Viewer | HTTP 200 |
| `/recovery/request` | Admin and Operator with deliberately invalid test body | HTTP 422 |
| `/recovery/request` | Viewer | HTTP 403 |

### Interpretation

- HTTP 401 confirms that an unauthenticated request is rejected.
- HTTP 403 confirms that an authenticated identity without the required permission is rejected.
- HTTP 422 on `/recovery/request` means the request reached FastAPI validation after authorization; the deliberately invalid test body was rejected.
- HTTP 200 on read endpoints confirms the tested roles could access those endpoints.

## 4. Recovery request state

The five most recently displayed recovery requests were:

| Request ID | Incident | Status |
|---|---|---|
| `077c7be4-3e70-484c-b617-da71989fbf98` | DemoApplicationUnavailable | rejected |
| `7cfb945f-20a2-4d26-b907-c3bd1bc9ed70` | DemoApplicationUnavailable | approved |
| `d26509a6-172e-4bd7-8185-dc317359f91f` | DemoApplicationUnavailable | pending_approval |
| `bcf6ce9a-5322-4520-ab2e-ca767a4150ec` | DemoApplicationUnavailable | pending_approval |
| `95876381-37ae-410d-81f7-84f0f4760f8b` | DemoApplicationUnavailable | approved |

The two pending requests are retained. They have not been approved or rejected as part of this documentation step.

## 5. Security controls

The implementation includes:

- API-key authentication.
- Role-based authorization.
- Separate viewer, operator, admin, and service identities.
- Service-only access to automated recovery recommendations.
- Admin-only recovery approval and rejection.
- Human approval before controlled recovery execution.
- An allowlist restricting the container eligible for recovery.
- Evidence-based AI recommendations with uncertainty handling.

## 6. Verification limitations

Some test outcomes were confirmed verbally by the project owner rather than captured in this report as raw terminal output. The admin-only approval/rejection tests are not marked as independently verified here.

This report records the observed and user-confirmed results; it is not a formal penetration-test certification.

## 7. Next steps

- Continue testing authorization boundaries.
- Add automated security regression tests.
- Keep API keys and `.env` out of Git.
- Preserve human approval for recovery actions.
- Review pending recovery requests before taking action.
