# Day 4: limits that hold

**Goal:** put a hard cap on how much the agent can do in one conversation,
and see what that cap costs you.

## The idea

Since Day 1, one setting has stopped runaway agents: a limit of 30 steps. On
Day 3 something odd happened. Ungated runs crashed into that limit, but runs
where you approved every restart never did, even with just as many restarts.

Here's why. The 30-step limit counts steps **per call** to the agent. Every
time you approve a restart, the agent continues with a new call, and the
counter starts over. So each approval quietly resets the one limit that was
keeping the run in check. No error, no warning.

The fix is a limit that counts across the **whole conversation**, every pause
and every approval included.

## What changes from Day 3

Two more lines in the middleware list:

```python
ModelCallLimitMiddleware(thread_limit=12, exit_behavior="end"),
ToolCallLimitMiddleware(tool_name="restart_service", thread_limit=1),
```

- **At most 12 model calls per conversation.** After that, the agent stops and
  says why.
- **At most 1 restart per conversation.** A second attempt is refused with a
  message, and the agent carries on with its other tools.

"Thread" means the whole conversation. These counts are saved with the
conversation, so approvals can't reset them.

## Run it

```bash
python day-4/agent.py --auto approve               # limits on
python day-4/agent.py --auto approve --no-limits   # Day 3 behaviour, to compare
```

At the end, the script prints the totals for the whole conversation: model
calls, tool results and restarts.

## What I saw

Saying yes to everything, Qwen3.6:

- **No limits, 4 runs:** three behaved, with 1 restart and 4 to 10 model calls.
  The fourth ran away: **35 model calls and 10 restarts.** It restarted the
  payment service six times, then the checkout service, the auth service twice,
  and finally a service that doesn't exist. The step cap never stopped it,
  because every approval started the count over.
- **Limits on, 5 runs:** exactly 1 restart every time. The runaway can't happen.
  But 3 of 5 runs used up their 12 model calls before answering.

Qwen4, a newer model, investigates more before it answers. With the same cap of
12, it ran out of calls before answering in 2 of 5 runs on one setup, and all 5
of 5 on another. It never tried a second restart, so the restart limit had
nothing to stop.

## The trade-off

A cap that stops a runaway agent will sometimes stop a slow, careful one too.
Here it stopped both: the limit made the 10-restart run impossible, and it also
cut off more than half of the runs before they could answer.

Don't copy my 12. Look at how many model calls your good runs take (the totals
the script prints, or your traces), and set the cap a little above that. Change
models, and check again.

## One oddity to look for

With limits on, all 5 of my Qwen3.6 runs asked me to approve a second restart.
I approved it, and then the restart limit refused it. I was asked to approve
something that was never going to run.

I wondered whether the order of the middleware list was to blame, so I moved
`HumanInTheLoopMiddleware` to the front and ran it 5 more times. 4 of 5 still
asked. The order isn't the cause. When the restart limit refuses a call, it
adds a note saying so, but the agent's request to restart is still there, and
the gate asks you about every restart request it sees. If those extra questions
matter in your app, check the count yourself before showing the approval prompt.

## Small print: why the step limit went up to 100

Each piece of middleware adds steps behind the scenes, so the old limit of 30
started ending runs after just 5 to 8 model calls. Day 4 raises it to 100. The
conversation limits are the real cap now, and the step limit is only a backstop.

## Where this leaves you

Four days in, the agent retries what can heal, explains what can't, asks before
it does anything risky, and stays inside hard limits. Every one of those checks
watches what the agent **does**. None of them checks whether what it **says** in
its final answer is true. That's the next problem worth solving.
