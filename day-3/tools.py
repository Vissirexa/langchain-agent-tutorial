"""The two tools the agent can call.

The docstring and type hints are not comments here. LangChain turns them into
the tool schema the model reads, so they are part of the prompt. If the
docstring says one thing and the signature says another, the model follows
the signature and you get behaviour that looks like the model being dumb.
"""
import itertools
from datetime import datetime
from pathlib import Path

from langchain_core.tools import tool

from faults import maybe_fail

LOGS_PATH = Path(__file__).resolve().parents[1] / "fixtures" / "logs.txt"

# A fake service registry. In a real system this would be your metrics or
# orchestration API. All data in this tutorial is synthetic.
SERVICES = {
    "checkout-service": {"error_rate": 0.31, "p99_latency_ms": 3180, "instance_count": 6, "max_instance_count": 6},
    "payment-service": {"error_rate": 0.22, "p99_latency_ms": 4870, "instance_count": 2, "max_instance_count": 6},
    "inventory-service": {"error_rate": 0.002, "p99_latency_ms": 210, "instance_count": 4, "max_instance_count": 6},
    "auth-service": {"error_rate": 0.004, "p99_latency_ms": 95, "instance_count": 3, "max_instance_count": 6},
}


def _parse(ts: str) -> datetime:
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))


@tool
def search_logs(query: str, service: str, minutes: int) -> list[str]:
    """Search recent log lines for one service. Returns at most 4 lines, newest first.

    Args:
        query: Text to match anywhere in the log line, e.g. "ERROR", "timeout".
        service: Service name. All services end in "-service", e.g. "checkout-service".
        minutes: Only return lines from the last N minutes.
    """
    maybe_fail("search_logs")
    lines = LOGS_PATH.read_text().splitlines()[::-1]
    newest = _parse(lines[0].split()[0])  # "now" is the newest line in the file

    def recent(line: str) -> bool:
        return (newest - _parse(line.split()[0])).total_seconds() / 60 < minutes

    matches = (l for l in lines if query in l and l.split()[2] == service and recent(l))
    return list(itertools.islice(matches, 4))  # cap output so the context stays small


@tool
def get_service_health(service: str) -> dict:
    """Get current health metrics for one service: error rate, p99 latency,
    running instances and the maximum instances it is allowed to scale to.

    Args:
        service: Service name. All services end in "-service", e.g. "payment-service".
    """
    if service not in SERVICES:
        return {"error": f"Unknown service {service!r}. Known services: {sorted(SERVICES)}"}
    return {"service": service, **SERVICES[service]}


RESTARTS: list[str] = []  # so you can see what the agent actually did


@tool
def restart_service(service: str) -> str:
    """Restart a service. This is disruptive and cannot be undone.

    Args:
        service: Service name. All services end in "-service", e.g. "payment-service".
    """
    # Fake: nothing really restarts and the health numbers never change.
    RESTARTS.append(service)
    print(f"  [RESTART] {service}")
    return f"{service} restarted"
