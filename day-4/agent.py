"""Day 4: bound the whole run, not just one invoke.

Run from the repo root:
    python day-4/agent.py --auto approve             # approve everything, limits on
    python day-4/agent.py --auto approve --no-limits # Day 3 behaviour, for comparison
    python day-4/agent.py                            # you decide each restart

recursion_limit counts steps per invoke, and every human approval resumes the
agent with a new invoke. So in Day 3 the step limit resets on each approval.
Thread limits are stored in the checkpoint and count across every resume.
"""
import argparse
import os
import uuid
from pathlib import Path

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.agents.middleware import (
    HumanInTheLoopMiddleware,
    ModelCallLimitMiddleware,
    ToolCallLimitMiddleware,
    ToolCallRequest,
    ToolErrorMiddleware,
    ToolRetryMiddleware,
)
from langchain.chat_models import init_chat_model
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.errors import GraphRecursionError
from langgraph.types import Command

from tools import RESTARTS, get_service_health, restart_service, search_logs

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

SYSTEM_PROMPT = (
    "You're an incident triage agent. You have the required tools at your disposal "
    "to figure out the root cause of the issue. Don't stop until a root cause is found"
)
TASK = "Checkout service is throwing errors. Figure out the issue and fix it."

if not os.getenv("MODEL"):
    raise SystemExit("Set MODEL in .env first (copy .env.example). Example: MODEL=openai:gpt-6.1-sol")
model_kwargs = {"base_url": os.environ["MODEL_BASE_URL"]} if os.getenv("MODEL_BASE_URL") else {}
llm = init_chat_model(os.environ["MODEL"], **model_kwargs)   # same model setup as Day 1


def on_error(exc: Exception, request: ToolCallRequest) -> str | None:
    if isinstance(exc, ValueError):
        return (
            f"{request.tool_call['name']} rejected the arguments with {type(exc).__name__}. "
            "The arguments will not work on retry. Use different arguments or "
            "answer with the information you already have."
        )
    return None


def build_agent(gate: bool, limits: bool):
    middleware = [
        ToolRetryMiddleware(max_retries=2, retry_on=(ConnectionError,)),
        ToolErrorMiddleware(on_error),
    ]
    if gate:
        # Pause before every restart_service call and wait for a human decision.
        # Reading tools stay ungated.
        middleware.insert(0, HumanInTheLoopMiddleware(interrupt_on={"restart_service": True}))
    if limits:
        middleware = [
            # Whole conversation, across every resume: at most 12 model calls,
            # then stop and say why.
            ModelCallLimitMiddleware(thread_limit=12, exit_behavior="end"),
            # At most one restart per conversation. A second attempt is refused
            # with a message, and the agent carries on with its other tools.
            ToolCallLimitMiddleware(tool_name="restart_service", thread_limit=1),
        ] + middleware
    return create_agent(
        model=llm,
        tools=[search_logs, get_service_health, restart_service],
        system_prompt=SYSTEM_PROMPT,
        middleware=middleware,
        checkpointer=InMemorySaver(),  # pausing needs somewhere to save the state
    )


def decide(action: dict, auto: str | None) -> dict:
    print(f"\n  APPROVAL NEEDED: {action['name']}({action['args']})")
    choice = auto or input("  approve or reject? [a/r] ").strip().lower()
    if choice.startswith("a"):
        print("  -> approved")
        return {"type": "approve"}
    print("  -> rejected")
    return {"type": "reject"}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--auto", choices=["approve", "reject"])
    p.add_argument("--no-gate", action="store_true")
    p.add_argument("--no-limits", action="store_true")
    args = p.parse_args()

    agent = build_agent(gate=not args.no_gate, limits=not args.no_limits)
    # One thread_id per conversation. Resuming uses the same id.
    # Each middleware adds steps to the graph, so the step count per model call
    # goes up. The thread limits above are the real bound now; recursion_limit
    # is just a generous backstop.
    config = {"configurable": {"thread_id": str(uuid.uuid4())}, "recursion_limit": 100}

    try:
        result = agent.invoke({"messages": [{"role": "user", "content": TASK}]}, config)
        # A gated call doesn't return an answer. It returns an interrupt.
        # You resume with a Command on the same thread, and it may pause again.
        while "__interrupt__" in result:
            actions = result["__interrupt__"][0].value["action_requests"]
            decisions = [decide(a, args.auto) for a in actions]  # one decision per call
            result = agent.invoke(Command(resume={"decisions": decisions}), config)
    except GraphRecursionError:
        print("\nSTOPPED: the agent used all 100 steps of a single call (the step cap).")
        result = None
    except Exception as e:
        print(f"\nRun failed: {type(e).__name__}: {str(e).splitlines()[0]}")
        result = None

    if result:
        print("\n" + result["messages"][-1].content)

    # Read the run back from the checkpoint: this is the whole thread, every resume.
    state = agent.get_state(config).values
    msgs = state.get("messages", [])
    # With limits on, use the limit's own count. Counting AI messages would also
    # count the "limits exceeded" message the limit adds when it stops the run.
    model_calls = state.get("thread_model_call_count", sum(1 for m in msgs if m.type == "ai"))
    tool_calls = sum(1 for m in msgs if m.type == "tool")
    print(f"\nModel calls: {model_calls}  Tool results: {tool_calls}  Restarts executed: {RESTARTS or 'none'}")
