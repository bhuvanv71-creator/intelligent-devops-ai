import json
from pathlib import Path
from datetime import datetime, timezone
from threading import Lock

HISTORY_FILE = Path(__file__).parent / "incident-history" / "incidents.json"
history_lock = Lock()


def save_incident(incident_data, ai_analysis):
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "incident": incident_data.get("incident"),
        "logs": incident_data.get("logs"),
        "metrics": incident_data.get("metrics"),
        "ai_analysis": ai_analysis
    }

    with history_lock:
        HISTORY_FILE.parent.mkdir(parents=True, exist_ok=True)

        if HISTORY_FILE.exists():
            try:
                records = json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
                if not isinstance(records, list):
                    records = []
            except (json.JSONDecodeError, OSError):
                records = []
        else:
            records = []

        records.append(record)
        records = records[-100:]

        HISTORY_FILE.write_text(
            json.dumps(records, indent=4),
            encoding="utf-8"
        )

    return record


def get_incidents():
    with history_lock:
        if not HISTORY_FILE.exists():
            return []

        try:
            records = json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
            return records if isinstance(records, list) else []
        except (json.JSONDecodeError, OSError):
            return []