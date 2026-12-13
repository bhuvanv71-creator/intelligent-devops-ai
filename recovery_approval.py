import json
import uuid
from pathlib import Path
from datetime import datetime, timezone
from threading import Lock

APPROVAL_FILE = (
    Path(__file__).parent
    / "incident-history"
    / "recovery-approvals.json"
)

approval_lock = Lock()


def load_approvals():
    if not APPROVAL_FILE.exists():
        return []

    try:
        data = json.loads(
            APPROVAL_FILE.read_text(encoding="utf-8")
        )
        return data if isinstance(data, list) else []
    except (json.JSONDecodeError, OSError):
        return []


def save_approvals(records):
    APPROVAL_FILE.parent.mkdir(parents=True, exist_ok=True)

    APPROVAL_FILE.write_text(
        json.dumps(records, indent=4),
        encoding="utf-8"
    )


def create_recovery_request(incident, proposed_action):
    if proposed_action != "restore_application":
        raise ValueError("Unsupported recovery action")

    record = {
        "request_id": str(uuid.uuid4()),
        "incident": incident,
        "proposed_action": proposed_action,
        "status": "pending_approval",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "decision_at": None
    }

    with approval_lock:
        records = load_approvals()
        records.append(record)
        save_approvals(records)

    return record


def get_recovery_requests():
    with approval_lock:
        return load_approvals()


def update_recovery_request(request_id, decision):
    if decision not in ("approved", "rejected"):
        raise ValueError("Invalid decision")

    with approval_lock:
        records = load_approvals()

        for record in records:
            if record["request_id"] == request_id:

                if record["status"] != "pending_approval":
                    raise ValueError(
                        "This request has already been processed"
                    )

                record["status"] = decision
                record["decision_at"] = (
                    datetime.now(timezone.utc).isoformat()
                )

                save_approvals(records)
                return record

    raise ValueError("Recovery request not found")