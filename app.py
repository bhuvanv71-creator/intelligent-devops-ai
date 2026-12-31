from fastapi import FastAPI, HTTPException, Depends
import subprocess
import logging
from fastapi.responses import Response
from pydantic import BaseModel, Field, ConfigDict
class IncidentRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    incident: str = Field(min_length=1, max_length=200)
    logs: str = Field(
        default="No application logs provided",
        max_length=10000
    )
    metrics: str = Field(
        default="No additional metrics provided",
        max_length=5000
    )
    alert_status: str = Field(
        default="firing",
        min_length=1,
        max_length=30
    )


class RecoveryRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    incident: str = Field(min_length=1, max_length=200)
    proposed_action: str = Field(min_length=1, max_length=100)
from prometheus_client import Counter, Gauge, generate_latest, CONTENT_TYPE_LATEST

from ai.ollama_client import (
    analyze_incident,
    recommend_recovery_action
)

from incident_history import save_incident, get_incidents

from recovery_approval import (
    create_recovery_request,
    get_recovery_requests,
    update_recovery_request
)

from security.auth import Role, require_role, require_service
from security.api_protection import RequestSizeLimitMiddleware, RateLimitMiddleware

logger = logging.getLogger(__name__)

app = FastAPI(
    title="Intelligent DevOps AI Platform",
    description="AI-powered DevOps automation with human-approved recovery",
    version="1.3.0"
)

app.add_middleware(RequestSizeLimitMiddleware)
app.add_middleware(RateLimitMiddleware)

application_healthy = True

incident_counter = Counter(
    "devops_incidents_total",
    "Total number of incidents"
)

application_status = Gauge(
    "application_health_status",
    "Application health status"
)

application_status.set(1)


@app.get("/")
def home():
    return {
        "message": "Intelligent DevOps AI Platform",
        "status": "running",
        "version": "1.3.0"
    }


@app.get("/health")
def health():
    if not application_healthy:
        raise HTTPException(
            status_code=503,
            detail="Application is unhealthy"
        )

    return {"status": "healthy"}


@app.post("/simulate-failure", dependencies=[Depends(require_role(Role.ADMIN))])
def simulate_failure():
    global application_healthy

    application_healthy = False
    application_status.set(0)
    incident_counter.inc()

    return {"message": "Application failure simulated"}


@app.post("/recover", dependencies=[Depends(require_role(Role.ADMIN))])
def recover():
    global application_healthy

    application_healthy = True
    application_status.set(1)

    return {"message": "Application recovered"}


@app.get("/metrics")
def metrics():
    return Response(
        generate_latest(),
        media_type=CONTENT_TYPE_LATEST
    )


@app.post("/ai/analyze", dependencies=[Depends(require_role(Role.OPERATOR))])
def ai_analyze(request: IncidentRequest):
    incident_data = {
        "incident": request.incident,
        "logs": request.logs,
        "metrics": request.metrics
    }

    try:
        result = analyze_incident(incident_data)

        save_incident(incident_data, result)

        return {
            "status": "analysis_completed",
            "ai_analysis": result
        }

    except Exception as error:
        logger.error("AI incident analysis failed (%s)", type(error).__name__)
        raise HTTPException(
            status_code=503,
            detail="AI analysis is temporarily unavailable"
        ) from None


@app.post("/ai/recommend-recovery", dependencies=[Depends(require_service)])
def ai_recovery_recommendation(request: IncidentRequest):
    incident_data = {
        "incident": request.incident,
        "logs": request.logs,
        "metrics": request.metrics
    }

    try:
        if request.alert_status.strip().lower() != "firing":
            recommendation = {
                "recommended_action": "no_action",
                "reason": "The alert is not firing. Recovery is not recommended."
            }
        else:
            recommendation = recommend_recovery_action(incident_data)

        action = recommendation.get("recommended_action")

        if action not in ("restore_application", "no_action"):
            action = "no_action"

        # Keep the original health check for simulated ApplicationDown alerts.
        # Blackbox HTTP alerts monitor a separate application endpoint.
        if request.incident == "ApplicationDown" and application_healthy:
            action = "no_action"

        recovery_request = None

        if action == "restore_application":
            recovery_request = create_recovery_request(
                request.incident,
                action
            )

        return {
            "status": "recommendation_completed",
            "ai_recommendation": {
                "recommended_action": action,
                "reason": recommendation.get("reason")
            },
            "recovery_request": recovery_request,
            "approval_required": recovery_request is not None,
            "message": (
                "Recovery request created. Human approval is required."
                if recovery_request
                else "No recovery request created."
            )
        }

    except Exception as error:
        logger.error("AI recovery recommendation failed (%s)", type(error).__name__)
        raise HTTPException(
            status_code=503,
            detail="AI recovery recommendation is temporarily unavailable"
        ) from None


@app.get("/incidents", dependencies=[Depends(require_role(Role.VIEWER))])
def incident_history():
    records = get_incidents()

    return {
        "total_incidents": len(records),
        "incidents": records
    }


@app.post("/recovery/request", dependencies=[Depends(require_role(Role.OPERATOR))])
def request_recovery(request: RecoveryRequest):
    try:
        result = create_recovery_request(
            request.incident,
            request.proposed_action
        )

        return {
            "message": "Recovery request created",
            "recovery_request": result
        }

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )


@app.get("/recovery/requests", dependencies=[Depends(require_role(Role.VIEWER))])
def list_recovery_requests():
    records = get_recovery_requests()

    return {
        "total_requests": len(records),
        "requests": records
    }


@app.post("/recovery/approve/{request_id}")
def approve_recovery(request_id: str, current_role: Role = Depends(require_role(Role.ADMIN))):
    records = get_recovery_requests()

    recovery_record = next(
        (r for r in records if r["request_id"] == request_id),
        None
    )

    if recovery_record is None:
        raise HTTPException(status_code=404, detail="Recovery request not found")

    if recovery_record["status"] != "pending_approval":
        raise HTTPException(status_code=400, detail="Request already processed")

    if recovery_record["proposed_action"] != "restore_application":
        raise HTTPException(status_code=400, detail="Unsupported recovery action")

    container_name = "ai-recovery-demo"

    try:
        subprocess.run(
            ["docker", "restart", container_name],
            capture_output=True,
            text=True,
            timeout=60,
            check=True
        )

        result = subprocess.run(
            ["docker", "inspect", "--format", "{{.State.Running}}", container_name],
            capture_output=True,
            text=True,
            timeout=15,
            check=True
        )

        if result.stdout.strip().lower() != "true":
            raise RuntimeError("Container is not running after restart")

        update_recovery_request(request_id, "approved")

        return {
            "message": "Recovery approved and executed",
            "status": "recovered",
            "container": container_name,
            "container_status": "running",
            "request_id": request_id
        }

    except subprocess.CalledProcessError as error:
        logger.error(
            "Docker recovery command failed (exit code %s)",
            error.returncode
        )
        raise HTTPException(
            status_code=503,
            detail="Recovery execution failed"
        ) from None

    except subprocess.TimeoutExpired:
        logger.warning("Docker recovery operation timed out")
        raise HTTPException(
            status_code=504,
            detail="Recovery operation timed out"
        ) from None

    except RuntimeError as error:
        logger.error("Docker recovery verification failed (%s)", type(error).__name__)
        raise HTTPException(
            status_code=503,
            detail="Recovery verification failed"
        ) from None

    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))


@app.post("/recovery/reject/{request_id}")
def reject_recovery(request_id: str, current_role: Role = Depends(require_role(Role.ADMIN))):
    try:
        result = update_recovery_request(
            request_id,
            "rejected"
        )

        return {
            "message": "Recovery request rejected",
            "status": result["status"],
            "request_id": request_id
        }

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )
