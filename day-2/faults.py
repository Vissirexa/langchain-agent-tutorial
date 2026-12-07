"""Deliberate tool failures, so you can watch the agent handle them.

FAULT_MODE=none       everything works
FAULT_MODE=transient  the log store drops the first 2 calls, then recovers (like a network blip)
FAULT_MODE=permanent  every call fails with a bad-field error (like a bug, retrying never helps)
"""
import os

_calls: dict[str, int] = {}


def maybe_fail(tool_name: str) -> None:
    mode = os.getenv("FAULT_MODE", "none")
    _calls[tool_name] = _calls.get(tool_name, 0) + 1
    if mode == "transient" and _calls[tool_name] <= 2:
        raise ConnectionError(f"log store unavailable (attempt {_calls[tool_name]})")
    if mode == "permanent":
        raise ValueError("unknown log field 'severity'")
