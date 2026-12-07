# Day 2: when a tool breaks

**Goal:** break one of the agent's tools on purpose, watch how it reacts, and
fix it with two small changes.

## The idea

Tools fail. A network blip, a bug, a service that's down. There are two kinds:

- **A blip** goes away if you try again. Retrying is the right move.
- **A bug** fails the same way every time. Retrying just wastes steps.

When a tool fails, the agent only knows what the error message tells it. If
the message says "please try again", it will, over and over. So the fix is
mostly about what the model gets to read.

**One thing to know first: the step cap.** The agent works in steps: think,
use a tool, read the result, repeat. Since Day 1, `agent.py` gives it at most
30 steps per question. If it hasn't answered by then, LangChain stops it, and
you get no answer. That cap is what ends a run that gets stuck.

## Run it

From the top folder of the repo:

```bash
python day-2/agent.py --fault transient          # a blip: fails twice, then works
python day-2/agent.py --fault permanent --naive  # a bug, with no fixes
python day-2/agent.py --fault permanent          # a bug, with both fixes
```

`--fault` breaks the log search tool. The health tool keeps working.

## What you'll see

**The blip** is handled for you. LangChain retries the tool quietly, the third
try works, and the model never even knows.

**The bug with no fixes** is where it goes wrong. After three failed
tries, LangChain hands the model a note that ends with "Please try again." So it
does, often with exactly the same request, and every failure makes the
conversation longer. Some runs only stop when they hit the 30-step cap. Those
end like this:

```
  tool call: search_logs({'query': 'ERROR', 'service': 'checkout-service', 'min': 5})
  tool call: search_logs({'query': 'ERROR', 'service': 'checkout-service', 'min': 5})
  tool call: search_logs({'query': 'ERROR', 'service': 'checkout-service', 'min': 5})
  ...

15 tool calls

STOPPED: the agent used all 30 steps without giving an answer (the step cap).
Look at the tool calls above. Did it keep asking for the same thing?
```

**The bug with both fixes** mostly behaves: the agent gives up on the broken
tool and works with what it has.

## The two fixes

**Fix 1: only retry what can heal, and tell the truth about what can't.**

LangChain calls these add-ons *middleware*: small pieces that wrap around the
agent's loop and step in when something happens, like a tool failing. Day 2
uses two of them:

```python
middleware = [
    ToolRetryMiddleware(max_retries=2, retry_on=(ConnectionError,)),  # retry blips only (a blip is a ConnectionError)
    ToolErrorMiddleware(on_error),                                    # explain bugs
]
```

`on_error` in `agent.py` turns a bug into a plain message: these arguments were
rejected, they won't work if you retry, try something else or answer with what
you have.

One trap: the order of that list matters. The error handler sits closest to the
tool, so it sees every error first. If it also turned blips into a message,
the retry would never happen, and nothing would warn you.

**Fix 2: rewrite the tool descriptions.** Compare `tools_before.py` (Day 1's
tools) with `tools.py`. Day 1's log tool called its time argument `min` and described it in
a long paragraph. The health tool never said what it returns. The new versions
say exactly what each tool does and returns, in a few short lines. The model
has nothing else to go on, so this is real reliability work.

## What I saw

Six runs of each setup on Qwen3.6, with the log tool permanently broken, all on
the same day (Dec 7):

- **No fixes:** 6 of 6 runs got stuck until the step cap stopped them. Three of
  them sent the identical request 14 times in a row (the output above).
- **Better descriptions only:** 2 of 6 got stuck.
- **Honest error messages only:** 1 of 6 got stuck.
- **Both fixes:** 0 of 6 got stuck. Every run answered, in 6 to 15 tool calls.

Each fix helps on its own, and together they solved it, at least in these six
runs. A note on luck: when I ran the no-fixes and both-fixes setups on Dec 2,
they got stuck 2 of 6 and 1 of 6 times. Same model, same code, different day.
That's why every number here comes with how many runs it took.

A newer model, Qwen4, got stuck 0 of 6 times even with no fixes. It changed its
request instead of repeating it, never sending the same one more than twice.
Newer models hide this problem. Your model might not.

## Try one fix at a time

```bash
python day-2/agent.py --fault permanent --default-retry      # only the better descriptions
python day-2/agent.py --fault permanent --old-descriptions   # only the honest error messages
```

## Try this

Read the final answer from a run with the broken log tool that finished. The
agent never saw a single log line, yet it still gave an answer. Is it right?
A crash tells you something went wrong. A confident answer from half the
evidence doesn't.

## Next

Day 3: give the agent a tool that can do damage, and put a human in front of it.
