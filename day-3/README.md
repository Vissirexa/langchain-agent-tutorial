# Day 3: a human in front of the dangerous tool

**Goal:** give the agent a tool that can do damage, see what it does with it,
then make it ask you first.

## The idea

So far the agent could only read: logs and health numbers. Today it gets a
tool that changes things, `restart_service`, and its job changes from "figure
out the issue" to "figure out the issue **and fix it**."

Remember the cause: the payment service runs on 2 of its allowed 6 servers. A
restart can't fix that. Only adding servers can, and the agent has no tool for
that. Watch what it does anyway.

The restart tool is fake. It records the restart and says "restarted", and
nothing changes. That's close to real life, where a fix can take minutes to
show up in the numbers.

One reminder from Day 2: the agent gets **30 steps per question** (think, use a
tool, read the result, repeat). If it hasn't answered by then, LangChain stops
it and you get no answer. A run that stops this way ends with
`STOPPED: the agent used all 30 steps without giving an answer (the step cap).`

## Run it without a gate first

```bash
python day-3/agent.py --no-gate
```

Each `[RESTART]` line is a restart the agent chose on its own.

## Add the gate

One line pauses the agent before every restart and waits for you:

```python
HumanInTheLoopMiddleware(interrupt_on={"restart_service": True})
```

Pausing means the conversation has to be saved somewhere while it waits, so
`agent.py` also adds a `checkpointer` (in-memory storage) and a `thread_id`
(a name for this conversation).

Things that are bound to surprise you while wiring it up:

1. **The agent doesn't return an answer when it pauses.** It returns early,
   with a note saying what it wants to do.
2. **You continue it with a second call** that carries your decision, on the
   same `thread_id`.
3. **It needs a loop, not a single check.** After you approve one restart, it
   can ask for another.

## Run it with the gate

```bash
python day-3/agent.py                  # you decide each restart
python day-3/agent.py --auto reject    # say no to everything
python day-3/agent.py --auto approve   # say yes to everything
```

## What I saw

Four runs each on Qwen3.6:

- **No gate:** every run restarted the payment service, even though a restart
  can't add servers. One run restarted it three times. Two of four kept going
  until the step cap stopped them, with no answer.
- **Saying no to everything:** no restarts. One run asked to restart a second
  time, right after I'd said no.
- **Saying yes to everything:** 1 or 2 restarts per run, about the same as no
  gate. But not one run hit the step cap, while two ungated runs did. Day 4
  explains why.

Runs vary. Qwen4, a newer model, restarted
less (1 or 2 times with no gate), but it too restarted the wrong service once
in each of my two Qwen4 test sets.

## Read the answer, not just the actions

After you say no, read the agent's final advice. In my four rejected runs on
Qwen3.6, three recommended adding servers, which is right. But two still
suggested a restart: one as a fallback, and one as *the* fix, claiming a restart
would let the service scale up. Qwen4 recommended adding servers in 7 of 8
rejected runs, but 6 of those 8 still offered to run the restart anyway.

The gate watches what the agent **does**. Nothing watches what it **says**.

## Try this

Run it without the gate and read the agent's reasoning in your trace (see
[SETUP.md](../SETUP.md#seeing-every-step-tracing)) right before a restart. In
one of my earlier runs it wrote that adding servers was the fix, noted that restart was
its only tool, and restarted anyway.

## Next

Day 4: a limit that still holds when you keep clicking approve.
