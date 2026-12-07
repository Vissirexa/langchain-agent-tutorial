"""Day 1: an incident-triage agent with create_agent.

Run from the repo root:
    python day-1/agent.py
    python day-1/agent.py "Payment service is slow. Find out why."
"""
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.chat_models import init_chat_model

from tools import get_service_health, search_logs

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

SYSTEM_PROMPT = (
    "You're an incident triage agent. You have the required tools at your disposal "
    "to figure out the root cause of the issue. Don't stop until a root cause is found"
)

# Pick the model in .env, not in code. MODEL is "provider:model-name", e.g.
# "openai:gpt-6.1-sol", "anthropic:claude-sonnet-5-5", "ollama:gemma4".
# MODEL_BASE_URL is only for a local or self-hosted server.
if not os.getenv("MODEL"):
    raise SystemExit("Set MODEL in .env first (copy .env.example). Example: MODEL=openai:gpt-6.1-sol")
model_kwargs = {"base_url": os.environ["MODEL_BASE_URL"]} if os.getenv("MODEL_BASE_URL") else {}
llm = init_chat_model(os.environ["MODEL"], **model_kwargs)

# The whole agent: a model, a list of tools, and a system prompt.
# create_agent builds the loop for you: call the model, run any tools it
# asks for, feed the results back, repeat until it answers without a tool call.
agent = create_agent(
    model=llm,
    tools=[search_logs, get_service_health],
    system_prompt=SYSTEM_PROMPT,
)

if __name__ == "__main__":
    question = " ".join(sys.argv[1:]) or "Checkout service is throwing errors. Figure out the issue."
    try:
        result = agent.invoke(
            {"messages": [{"role": "user", "content": question}]},
            config={"recursion_limit": 30},  # a hard cap on loop steps
        )
    except Exception as e:  # any tool exception, or GraphRecursionError if the loop never ends
        print(f"Run failed: {type(e).__name__}: {str(e).splitlines()[0]}")
        raise SystemExit(1)
    for msg in result["messages"]:
        for call in getattr(msg, "tool_calls", None) or []:
            print(f"  tool call: {call['name']}({call['args']})")
    print("\n" + result["messages"][-1].content)
