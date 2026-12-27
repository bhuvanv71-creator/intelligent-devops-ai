import hmac
import os
from enum import Enum
from typing import Annotated

from dotenv import load_dotenv
from fastapi import Depends, HTTPException, status
from fastapi.security import APIKeyHeader

load_dotenv()

class Role(str, Enum):
    VIEWER = "viewer"
    OPERATOR = "operator"
    ADMIN = "admin"
    SERVICE = "service"

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)

CREDENTIALS = {
    Role.ADMIN: os.getenv("ADMIN_API_KEY"),
    Role.OPERATOR: os.getenv("OPERATOR_API_KEY"),
    Role.VIEWER: os.getenv("VIEWER_API_KEY"),
    Role.SERVICE: os.getenv("MONITORING_API_KEY"),
}

ROLE_LEVEL = {
    Role.VIEWER: 1,
    Role.OPERATOR: 2,
    Role.ADMIN: 3,
}

def authenticate(
    api_key: Annotated[str | None, Depends(api_key_header)]
) -> Role:
    if not api_key:
        raise HTTPException(status_code=401, detail="API key required")

    for role, configured_key in CREDENTIALS.items():
        if configured_key and hmac.compare_digest(api_key, configured_key):
            return role

    raise HTTPException(status_code=401, detail="Invalid API key")

def require_role(minimum_role: Role):
    if minimum_role not in ROLE_LEVEL:
        raise ValueError("Invalid human role requirement")

    def role_dependency(
        current_role: Annotated[Role, Depends(authenticate)]
    ) -> Role:
        if current_role not in ROLE_LEVEL:
            raise HTTPException(status_code=403, detail="Human role required")

        if ROLE_LEVEL[current_role] < ROLE_LEVEL[minimum_role]:
            raise HTTPException(status_code=403, detail="Insufficient permissions")

        return current_role

    return role_dependency

def require_service(
    current_role: Annotated[Role, Depends(authenticate)]
) -> Role:
    if current_role != Role.SERVICE:
        raise HTTPException(status_code=403, detail="Monitoring service identity required")

    return current_role
