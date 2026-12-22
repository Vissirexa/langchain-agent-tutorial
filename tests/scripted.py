"""Run a day's agent.py offline, with a scripted model in place of a real one.

The model's replies are written in the test, so no API key, network or local
model server is needed. Everything else (create_agent, the middleware, the
tools, the fixtures) is the real code a reader runs.
"""
import contextlib
import io
import itertools
import os
import runpy
import sys
from pathlib import Path
from unittest import mock

from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage
from pydantic import PrivateAttr

ROOT = Path(__file__).resolve().parents[1]
DAY_MODULES = ("tools", "tools_before", "faults")  # each day has its own copies
_ids = itertools.count(1)


class ScriptedModel(GenericFakeChatModel):
    """Replies with the scripted messages in order and records what it was shown."""

    _seen: list = PrivateAttr(default_factory=list)

    def bind_tools(self, tools, **kwargs):
        return self  # the script already decides which tools get called

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        self._seen.append(list(messages))
        return super()._generate(messages, stop=stop, run_manager=run_manager, **kwargs)

    @property
    def seen(self) -> list:
        return self._seen

    def tool_results(self) -> list[str]:
        """Every tool result the model was shown, in order, by the last call."""
        last = self._seen[-1] if self._seen else []
        return [str(m.content) for m in last if m.type == "tool"]


def call(name: str, **args) -> AIMessage:
    """A model turn that calls one tool."""
    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": f"call_{next(_ids)}"}])


def answer(text: str) -> AIMessage:
    """A model turn that answers without calling a tool, which ends the loop."""
    return AIMessage(content=text)


def answer_in_blocks(*texts: str) -> AIMessage:
    """The same, but as a list of content blocks, the shape some providers return
    (OpenAI's Responses API, for one)."""
    return AIMessage(content=[{"type": "text", "text": t, "annotations": []} for t in texts])


def forever(name: str, **args):
    """A model that never stops calling the same tool."""
    while True:
        yield call(name, **args)


def run_day(day: int, script, argv=()) -> tuple[int, str, ScriptedModel]:
    """Run day-<day>/agent.py as `python day-<day>/agent.py <argv>`.

    Returns (exit code, stdout, the model). The reader's .env is never read.
    """
    day_dir = ROOT / f"day-{day}"
    for name in DAY_MODULES:
        sys.modules.pop(name, None)  # fresh tools/faults state for every run
    model = ScriptedModel(messages=iter(script))
    out, code = io.StringIO(), 0
    env = {"MODEL": "scripted:offline-test", "FAULT_MODE": "none"}
    with contextlib.ExitStack() as stack:
        stack.enter_context(mock.patch.dict(os.environ, env))
        stack.enter_context(mock.patch("dotenv.load_dotenv", return_value=False))
        stack.enter_context(mock.patch("langchain.chat_models.init_chat_model", return_value=model))
        stack.enter_context(mock.patch("time.sleep"))  # retry backoff, not worth waiting for
        stack.enter_context(mock.patch.object(sys, "argv", [str(day_dir / "agent.py"), *argv]))
        stack.enter_context(mock.patch.object(sys, "path", [str(day_dir), *sys.path]))
        stack.enter_context(contextlib.redirect_stdout(out))
        try:
            runpy.run_path(str(day_dir / "agent.py"), run_name="__main__")
        except SystemExit as e:
            code = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
    for name in DAY_MODULES:
        sys.modules.pop(name, None)
    return code, out.getvalue(), model
