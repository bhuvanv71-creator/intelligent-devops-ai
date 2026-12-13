import json
import urllib.request
import urllib.error

OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL = "llama3.2:1b"


def analyze_incident(incident_data):

    prompt = f"""
You are a careful and experienced DevOps incident analysis assistant.

Your task is to analyze infrastructure and application incidents
using only the evidence provided.

INCIDENT DATA:
{json.dumps(incident_data, indent=2)}

Provide your analysis using this exact structure:

1. Incident Summary
Explain what happened using the supplied information.

2. Confirmed Observations
List only facts directly supported by the incident data.

3. Possible Root Causes
List reasonable possibilities.
Clearly state when there is insufficient evidence to identify
the actual root cause.

4. Recommended Diagnostic Steps
Suggest practical checks that can help identify the problem.

5. Safe Recovery Recommendations
Suggest safe recovery actions based on the available evidence.

6. Prevention Measures
Recommend monitoring, logging, testing, and configuration
improvements relevant to this incident.

STRICT RULES:

- Never invent logs, infrastructure, services, or environmental details.
- Never assume the application is running in production.
- Clearly distinguish confirmed facts from possible causes.
- Do not present guesses as confirmed root causes.
- If evidence is insufficient, explicitly say so.
- Recommend diagnostic checks before recovery actions.
- Never recommend deleting infrastructure, data, or resources.
- Never execute commands or claim an action has been performed.
- Do not recommend disabling network connectivity.
- Keep recommendations specific to the supplied evidence.
- Use clear, practical DevOps terminology.
"""

    payload = {
        "model": MODEL,
        "prompt": prompt,
        "stream": False
    }

    request = urllib.request.Request(
        OLLAMA_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            result = json.loads(response.read().decode("utf-8"))

        return {
            "model": MODEL,
            "analysis": result.get("response", "")
        }

    except urllib.error.URLError as error:
        raise RuntimeError(f"Could not connect to Ollama: {error}")

    except TimeoutError:
        raise RuntimeError("Ollama request timed out.")

    except json.JSONDecodeError:
        raise RuntimeError("Ollama returned an invalid response.")

def recommend_recovery_action(incident_data):
    """
    Make conservative, evidence-based recovery recommendations.
    Actual recovery always requires human approval.
    """

    incident = str(incident_data.get("incident", "")).strip()
    logs = str(incident_data.get("logs", "")).lower()

    if incident == "ApplicationDown":
        failure_indicators = (
            "down",
            "unhealthy",
            "unavailable",
            "failed",
            "not responding",
            "health status is 0",
            "application_health_status = 0"
        )

        if any(indicator in logs for indicator in failure_indicators):
            return {
                "recommended_action": "restore_application",
                "reason": (
                    "The ApplicationDown alert is firing and the supplied "
                    "incident description indicates an application failure. "
                    "A controlled recovery is recommended, subject to human approval."
                )
            }

    elif incident == "DemoApplicationUnavailable":
        expected_evidence = (
            "blackbox exporter cannot reach the nginx application at port 8088"
        )

        if expected_evidence in logs:
            return {
                "recommended_action": "restore_application",
                "reason": (
                    "The Blackbox HTTP alert reports that the Nginx application "
                    "at port 8088 is unreachable. A controlled recovery is "
                    "recommended, subject to human approval."
                )
            }

    return {
        "recommended_action": "no_action",
        "reason": (
            "The supplied incident evidence does not meet the conditions "
            "for a safe application recovery recommendation."
        )
    }
