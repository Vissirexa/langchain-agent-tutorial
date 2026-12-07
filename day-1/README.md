# Day 1: your first agent

**Goal:** run an agent, and see every decision it makes on the way to an answer.

## The idea

An agent is three things:

1. **A model** that does the thinking.
2. **Tools** it can use. Here, one reads a service's logs and one checks a service's health.
3. **Instructions** saying who it is and when it's done.

LangChain joins them together and runs the loop: the model picks a tool, the tool
runs, the model reads the result, and it repeats until it can answer.

## Run it

From the top folder of the repo (finish the [quickstart](../README.md#quickstart-about-15-minutes) first):

```bash
python day-1/agent.py
```

It prints each tool the agent used, then its answer. Run it two or three times;
the path changes from run to run.

## The mystery it's solving

An online store's checkout is failing. Here's what the agent can find:

- **Checkout's logs** say it keeps timing out while waiting on the payment service.
- **The payment service's logs** show slow requests, but no reason why.
- **The payment service's health** has the answer: it's running on 2 servers out of
  an allowed 6. Too few servers for the traffic, so requests pile up.

There's also a distraction: another service logs some warnings that have nothing to
do with the problem.

A good run goes: checkout logs, payment logs, payment health, then says
"payment-service doesn't have enough servers."

## What's in the code

Two small files, about 80 lines in all.

**`tools.py`** has the two tools. Each one is an ordinary Python function marked
with `@tool`. The text at the top of each function (its docstring) is the only
description the model ever sees, so that's how it decides when to use each tool.

**`agent.py`** puts it together. The important part is short:

```python
llm = init_chat_model(os.environ["MODEL"])       # the model, chosen in .env

agent = create_agent(
    model=llm,                                    # 1. the model
    tools=[search_logs, get_service_health],      # 2. the tools
    system_prompt=SYSTEM_PROMPT,                  # 3. the instructions
)
```

The rest asks the question, stops the loop after 30 steps so a confused model
can't run forever, and prints what happened.

## What to look for

- **Did it find the real cause?** Every one of my runs blamed the payment service.
  But did it say *why*, too few servers? Or did it describe slow responses and errors
  and stop there? With Qwen3.6, 1 run out of 6 named the cause. With Qwen4, all 6 did.
- **Did it see the number and ignore it?** Look for runs where it checked the payment
  service's health, got "2 servers out of 6" back, and never mentioned it.
- **How many steps did it take?** The shortest good path is three tool calls. My
  Qwen3.6 runs took 5 to 11.

Want to see the model's reasoning at each step, not just the tools it picked?
Turn on tracing ([SETUP.md](../SETUP.md#seeing-every-step-tracing)).

## Try this

Open `tools.py` and read the two docstrings as if you were the model: they're all
you know about these tools. Notice anything off? Hold that thought for Day 2.

## Next

Day 2: what happens when one of its tools breaks.
