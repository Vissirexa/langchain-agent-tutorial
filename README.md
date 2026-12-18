# Build an AI agent with LangChain, one day at a time

A beginner-friendly tutorial in four short lessons. Each lesson is one folder
with working code you can run.

**What's an AI agent?** A language model that can take actions. You give it a
goal and a few tools. It picks a tool, reads the result, decides what to do
next, and repeats until it has an answer.

**What you'll build:** an agent that investigates a made-up outage. An online
store's checkout is failing, and the agent has two tools: one reads a service's
logs, one checks a service's health. The real cause is hidden one step away
from where it starts looking. Everything is fake data that ships with the repo,
so nothing real can break.

**Who it's for:** you can run a Python script from a terminal. You don't need
any LangChain or AI experience.

| Day | Folder | You'll learn |
|---|---|---|
| 1 | [`day-1/`](day-1/) | What an agent is, and how to build one |
| 2 | [`day-2/`](day-2/) | What happens when one of its tools breaks |
| 3 | [`day-3/`](day-3/) | Making it ask you before doing something risky |
| 4 | [`day-4/`](day-4/) | Setting limits so it can't run away |

New days are added as they're published. If a folder isn't here yet, it's coming.

## Quickstart (about 15 minutes)

You need **Python 3.11 or newer**. Check with `python --version`
(on some Macs it's `python3`).

**1. Get the code and install it**

```bash
git clone https://github.com/Vissirexa/langchain-agent-tutorial.git
cd langchain-agent-tutorial
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # Windows: copy .env.example .env
```

**2. Choose a model.** Pick one of these two. You can switch later by changing
one line.

*Option A: OpenAI (easiest, costs money).* Get an API key at
[platform.openai.com](https://platform.openai.com/api-keys). Open `.env` and set:

```
MODEL=openai:gpt-6.1-sol
OPENAI_API_KEY=your-key-here
```

A Day 1 run uses roughly 5,000 to 10,000 tokens, which is a few cents.

*Option B: free, on your own computer.* Install [Ollama](https://ollama.com/download),
then download Google's Gemma 4 (about 10 GB) and LangChain's Ollama package:

```bash
ollama pull gemma4
pip install langchain-ollama
```

Open `.env` and set:

```
MODEL=ollama:gemma4
```

Small local models are slower and miss more than big hosted ones. In my test
runs, Gemma 4 always found the failing service but never said *why* it was
failing. That gap is exactly what Day 1 is about, so it's a fine place to start.

Other providers (Anthropic, Gemini, LM Studio, and more) are in [SETUP.md](SETUP.md).

**3. Run Day 1**

```bash
python day-1/agent.py
```

You'll see each tool the agent decided to use, then its answer. Something like:

```
  tool call: get_service_health({'service': 'checkout-service'})
  tool call: search_logs({'query': 'ERROR', 'service': 'checkout-service', 'min': 5})
  tool call: get_service_health({'service': 'payment-service'})
  ...

The issue is with the payment-service. It is experiencing high latency and a
significant error rate, which is causing the checkout-service to fail ...
```

Your run will differ. That's expected. Now open [day-1/README.md](day-1/README.md).

## Common problems

- **`Set MODEL in .env first`**: you haven't copied `.env.example` to `.env`, or `MODEL` is empty.
- **`Initializing ChatOllama requires the langchain-ollama package`** (or the same for Anthropic or Gemini): run the `pip install` the message names.
- **`OpenAIError: Missing credentials`**: `MODEL` is an `openai:` model but `OPENAI_API_KEY` in `.env` is empty. Paste your key, or switch to the free Ollama option.
- **`command not found: python`**: try `python3`. If neither works, install Python from [python.org](https://www.python.org/downloads/).
- **Connection refused** with Ollama: open the Ollama app (or run `ollama serve`) and try again.
- **The agent answers without using any tools**: the model doesn't support tools. Pick another.

## A note on results

Agents aren't predictable. Your model will make different choices from mine,
and the same model will make different choices on different runs. When a
lesson says what I saw, it says how many runs that was. Run things more than
once before you believe them, including what I tell you.

The numbers in the lessons come from Qwen3.6-35B and Qwen4-35B running locally
on a Mac.

## Versions

Pinned in `requirements.txt`: langchain 1.5.2, langgraph 1.2.25, langsmith 0.16.8.

## Tests

`python -m unittest discover -s tests` runs every day's `agent.py` end to end
with a scripted model in place of a real one, so it needs no API key and makes
no network calls. It checks the wiring each day teaches (retries, error
messages, the approval gate, the limits), not how well a real model does.

## License

MIT
