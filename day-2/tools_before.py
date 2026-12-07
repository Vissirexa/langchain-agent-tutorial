"""Day 1's tools, unchanged except for fault injection. Used by --old-descriptions and --naive.

LangChain builds each tool's schema from its type hints and docstring, and the
model reads that schema to decide what to call and with which arguments.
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
def search_logs(query: str, service: str, min: int) -> list[str]:
    """
    This function returns the list of service's log lines (maximum of 4) based on the query, service and min combination. All the fields are required.

    Args:
    query - The logs consist of timestamp, service name, log level (INFO, WARN, ERROR), trace id, and the actual action log. The log is free text. Pass the query accordingly.
    service - Provide the service name to fetch appropriate logs. The service names end with -service. For example, pass 'inventory-service' to get the inventory service logs.
    min - Fetch the latest logs within the specified amount of min. For example, pass '3' to get the latest logs within the last 3 min.
    """
    maybe_fail("search_logs")
    lines = LOGS_PATH.read_text().splitlines()[::-1]
    newest = _parse(lines[0].split()[0])  # "now" is the newest line in the file

    def recent(line: str) -> bool:
        return (newest - _parse(line.split()[0])).total_seconds() / 60 < min

    matches = (l for l in lines if query in l and l.split()[2] == service and recent(l))
    return list(itertools.islice(matches, 4))  # cap output so the context stays small


@tool
def get_service_health(service: str) -> dict:
    """
    This function returns the health state of a service. Use this tool when you suspect the health of a service.
    All the services within the system end with -service (example: checkout-service).
    The response is sent back as dictionary. If there is no information about the service, this funcion returns an exception message.
    """
    try:
        return {"service": service, **SERVICES[service]}
    except KeyError as e:
        return f"Entry {e} not found in services."
