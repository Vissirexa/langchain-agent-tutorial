"""Day 2: make the agent survive tool failures.

Run from the repo root:
    python day-2/agent.py --fault transient                 # a blip: retry absorbs it
    python day-2/agent.py --fault permanent --naive         # a bug, no fixes: watch it get stuck
    python day-2/agent.py --fault permanent                 # a bug, with both fixes
    python day-2/agent.py --fault permanent --default-retry      # only fix 2 (better descriptions)
    python day-2/agent.py --fault permanent --old-descriptions   # only fix 1 (honest errors)

Two fixes, both about what the model reads:
  1. Error messages: only retry errors that can heal, and tell the model the truth
     about the ones that can't (ToolRetryMiddleware + ToolErrorMiddleware).
     --default-retry switches this fix off.
  2. Tool descriptions: tools.py rewrites Day 1's docstrings (tools_before.py).
     The docstring is part of the prompt. --old-descriptions switches this fix off.
  --naive switches both off.
"""
import argparse
import os
from pathlib import Path

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.agents.middleware import ToolCallRequest, ToolErrorMiddleware, ToolRetryMiddleware
from langchain.chat_models import init_chat_model
from langgraph.errors import GraphRecursionError

import tools
import tools_before

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

SYSTEM_PROMPT = (
    "You're an incident triage agent. You have the required tools at your disposal "
    "to figure out the root cause of the issue. Don't stop until a root cause is found"
)

if not os.getenv("MODEL"):
    raise SystemExit("Set MODEL in .env first (copy .env.example). Example: MODEL=openai:gpt-6.1-sol")
model_kwargs = {"base_url": os.environ["MODEL_BASE_URL"]} if os.getenv("MODEL_BASE_URL") else {}
llm = init_chat_model(os.environ["MODEL"], **model_kwargs)   # same model setup as Day 1


def on_error(exc: Exception, request: ToolCallRequest) -> str | None:
    """Turn a tool exception into a message the model can act on.

    Return a string and the model sees it as the tool's result.
    Return None and the exception propagates (so the retry middleware can see it).
    """
    if isinstance(exc, ValueError):
        return (
            f"{request.tool_call['name']} rejected the arguments with {type(exc).__name__}. "
            "The arguments will not work on retry. Use different arguments or "
            "answer with the information you already have."
        )
    return None


def build_agent(default_retry: bool = False, old_descriptions: bool = False):
    if default_retry:
        # Library defaults: retry every exception, then tell the model "Please try again."
        middleware = [ToolRetryMiddleware(max_retries=2)]
    else:
        # Middleware nests in list order: retry is the OUTER layer, error handling
        # the INNER one, closest to the tool. So on_error sees each exception first.
        # It must return None for ConnectionError, or retry never gets to see it.
        middleware = [
            ToolRetryMiddleware(max_retries=2, retry_on=(ConnectionError,)),  # retry what can heal
            ToolErrorMiddleware(on_error),  # explain what can't
        ]
    t = tools_before if old_descriptions else tools
    return create_agent(
        model=llm,
        tools=[t.search_logs, t.get_service_health],
        system_prompt=SYSTEM_PROMPT,
        middleware=middleware,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--fault", choices=["none", "transient", "permanent"], default="none")
    p.add_argument("--default-retry", action="store_true", help="fix 1 off: library defaults for retries and errors")
    p.add_argument("--old-descriptions", action="store_true", help="fix 2 off: Day 1's tool descriptions")
    p.add_argument("--naive", action="store_true", help="both fixes off")
    args = p.parse_args()
    os.environ["FAULT_MODE"] = args.fault

    agent = build_agent(default_retry=args.naive or args.default_retry,
                        old_descriptions=args.naive or args.old_descriptions)
    question = {"messages": [{"role": "user", "content": "Checkout service is throwing errors. Figure out the issue."}]}

    # stream() instead of invoke() so we keep everything the agent did, even if it
    # gets stuck. recursion_limit is the step cap: 30 steps, then LangChain stops it.
    state, stuck = None, False
    try:
        for state in agent.stream(question, config={"recursion_limit": 30}, stream_mode="values"):
            pass
    except GraphRecursionError:
        stuck = True

    messages = state["messages"] if state else []
    calls = [c for m in messages for c in (getattr(m, "tool_calls", None) or [])]
    for c in calls:
        print(f"  tool call: {c['name']}({c['args']})")
    print(f"\n{len(calls)} tool calls\n")
    if stuck:
        print("STOPPED: the agent used all 30 steps without giving an answer (the step cap).\n"
              "Look at the tool calls above. Did it keep asking for the same thing?")
        raise SystemExit(1)
    print(messages[-1].content)
