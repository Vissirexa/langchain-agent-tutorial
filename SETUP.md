# Setup details

The [README quickstart](README.md#quickstart-about-15-minutes) covers the two
simplest options. This page has everything else.

## Choosing a model

All settings live in the `.env` file at the top of the repo. The model is one
line, `MODEL=provider:model-name`. The code never names a provider, so switching
models never means editing code.

Pick a model that supports **tool calling** (most current models do).

| You want | `MODEL=` | Also set in `.env` | Extra install |
|---|---|---|---|
| OpenAI | `openai:gpt-6.1-sol` | `OPENAI_API_KEY` | none |
| Anthropic | `anthropic:claude-sonnet-5-5` | `ANTHROPIC_API_KEY` | `pip install langchain-anthropic` |
| Google Gemini | `google_genai:<model>` | `GOOGLE_API_KEY` | `pip install langchain-google-genai` |
| Ollama (on your computer) | `ollama:gemma4` | nothing | `pip install langchain-ollama` |
| LM Studio, vLLM, llama.cpp, MLX servers (on your computer) | `openai:<model-name>` | `MODEL_BASE_URL` and `OPENAI_API_KEY` | none |

Bedrock, Azure, Groq, Mistral, OpenRouter and others work the same way. See
LangChain's [list of providers](https://docs.langchain.com/oss/python/langchain/models).

### Local servers (LM Studio, vLLM, llama.cpp, MLX)

These speak the same language as OpenAI's API, so you use the `openai:` prefix
and point it at your server:

```
MODEL=openai:<the model name your server shows>
MODEL_BASE_URL=http://localhost:1234/v1     # LM Studio's default; note the /v1
OPENAI_API_KEY=anything                     # ignored by local servers, but required
```

If you get "connection refused", the server isn't running or the URL is missing `/v1`.

## Seeing every step (tracing)

Optional, but recommended: every lesson gets more interesting when you can see
what the agent was thinking.

1. Make a free account and API key at [smith.langchain.com](https://smith.langchain.com).
2. In `.env`, set `LANGSMITH_API_KEY` to your key and `LANGSMITH_TRACING=true`.
3. Run any day again. The run shows up in LangSmith as a timeline: every message
   the model saw, every tool it used, and what came back.

No code changes needed. Leave `LANGSMITH_TRACING=false` until you have a key,
or you'll see login errors.

## Windows notes

- Activate the environment with `.venv\Scripts\activate`.
- Copy the settings file with `copy .env.example .env`.
- Everything else is the same.
