"""Who acts in the sample: Claude, a model behind a gateway, or a script. All three make real MCP calls."""
import json
import os
from dataclasses import dataclass, field

import anthropic
import httpx
from mcp import Client

MAX_TURNS = 8
MODEL = "claude-opus-5-6"
WAITING, DONE, HANDED_OVER = "waiting", "done", "handed over"
PAUSES = ("approval_required", "approval_stale")
SYSTEM = (
    "You carry out one service desk task with the tools you have. Use only facts from the task. When a tool refuses, "
    "read which field is missing and what is allowed, and call it again if the task gives you the answer. When the "
    "refusal says that a person has to act, or no tool fits, stop and say in one sentence what a person has to do. "
    "Finish with one sentence that says what was done."
)
_KEEP = {"type", "description", "enum", "const", "properties", "required", "items", "anyOf"}


@dataclass
class Run:
    tool: str
    task: dict
    gated: bool
    steps: list = field(default_factory=list)
    status: str = "running"
    acting: dict = field(default_factory=dict)
    last_call: tuple | None = None
    memory: list = field(default_factory=list)
    pending: list = field(default_factory=list)

    def say(self, who: str, text: str) -> None:
        self.steps.append({"type": "say", "who": who, "text": text})

    def public(self) -> dict:
        return {"tool": self.tool, "task": self.task["task"], "gated": self.gated, "steps": self.steps,
                "status": self.status, "acting": self.acting}


async def use(run: Run, client: Client, name: str, args: dict) -> dict:
    run.steps.append({"type": "call", "who": "agent", "tool": name, "arguments": args})
    answer = await client.call_tool(name, args)
    result = answer.structured_content or {"ok": False, "error": "failed", "message": "The tool gave no answer"}
    run.steps.append({"type": "result", "who": "gate" if run.gated else "instance", "result": result})
    run.last_call = (name, args)
    return result


class ScriptedAgent:
    """Follows a fixed plan, reads refusals, and fills in the fields they name if the task holds the answer."""
    about = {"kind": "script", "label": "A scripted agent is acting. No language model is connected."}

    async def start(self, run: Run, client: Client) -> None:
        names = [t.name for t in (await client.list_tools()).tools]
        if run.tool not in names:
            run.say("agent", f"I have no tool '{run.tool}'. A person has to do this.")
            run.status = HANDED_OVER
            return
        await self._go(run, client, dict(run.task["call"]))

    async def resume(self, run: Run, client: Client) -> None:
        await self._go(run, client, run.last_call[1])

    async def _go(self, run: Run, client: Client, args: dict) -> None:
        for _ in range(3):
            result = await use(run, client, run.tool, args)
            if result.get("ok"):
                run.status = DONE
                return
            if result.get("error") in PAUSES:
                run.status = WAITING
                return
            fields, detail = result.get("fields") or [], result.get("detail", "")
            names = {f.get("input") or f.get("field") for f in fields}
            known = {k: v for k, v in run.task["facts"].items()
                     if args.get(k) != v and (k in names or run.task.get("fields", {}).get(k, k) in detail)}
            if not known:
                break
            args = args | known
        run.say("agent", f"I cannot finish this. A person has to look at it: {result.get('message', '')}")
        run.status = HANDED_OVER


class ClaudeAgent:
    def __init__(self, client: anthropic.AsyncAnthropic | None = None, model: str = ""):
        self.api = client or anthropic.AsyncAnthropic(timeout=90, max_retries=1)
        self.model = model or os.environ.get("ANTHROPIC_MODEL") or MODEL
        self.about = {"kind": "claude", "label": f"Claude is acting ({self.model}, Anthropic Messages API)."}

    async def start(self, run: Run, client: Client) -> None:
        run.memory = [{"role": "user", "content": run.task["task"]}]
        await self._loop(run, client)

    async def resume(self, run: Run, client: Client) -> None:
        note = {"type": "text", "text": "A person has decided on the request. Send the same call again."}
        run.memory.append({"role": "user", "content": [*run.pending, note]})
        run.pending = []
        await self._loop(run, client)

    async def _loop(self, run: Run, client: Client) -> None:
        tools = [{"name": t.name, "description": t.description or "", "strict": True,
                  "input_schema": strict(t.input_schema)} for t in (await client.list_tools()).tools]
        for _ in range(MAX_TURNS):
            answer = await self.api.beta.messages.create(
                model=self.model, max_tokens=16000, system=SYSTEM, tools=tools, messages=run.memory,
                output_config={"effort": "medium"}, betas=["server-side-fallback-2026-07-01"], fallbacks="default")
            words = " ".join(b.text for b in answer.content if b.type == "text").strip()
            if answer.stop_reason not in ("tool_use", "end_turn"):
                run.say("agent", f"The model stopped early ({answer.stop_reason}). None of its calls were made.")
                run.status = HANDED_OVER
                return
            if words:
                run.say("agent", words)
            if answer.stop_reason == "end_turn":
                run.status = DONE if any(s["type"] == "result" and s["result"].get("ok") for s in run.steps[-3:]) \
                    else HANDED_OVER
                return
            run.memory.append({"role": "assistant", "content": answer.content})
            results, paused = [], False
            for block in answer.content:
                if block.type != "tool_use":
                    continue
                if paused:
                    result = {"ok": False, "error": "not_sent", "message": "Another call waits for a person"}
                else:
                    result = await use(run, client, block.name, dict(block.input))
                    paused = result.get("error") in PAUSES
                results.append({"type": "tool_result", "tool_use_id": block.id, "content": json.dumps(result),
                                "is_error": not result.get("ok")})
            if paused:
                run.pending, run.status = results, WAITING
                return
            run.memory.append({"role": "user", "content": results})
        run.say("agent", f"Stopped after {MAX_TURNS} turns.")
        run.status = HANDED_OVER


class GatewayAgent:
    """A plain chat endpoint without tool support: the model answers with one JSON object for each step."""
    FORM = ('\nAnswer with one JSON object and nothing else: {"tool": "<name>", "arguments": {...}} to call a tool, '
            'or {"done": "<one sentence>"} to stop.\nTools:\n')

    def __init__(self, url: str, transport: httpx.AsyncBaseTransport | None = None):
        self.url, self.transport = url.rstrip("/"), transport
        self.about = {"kind": "gateway", "label": "A language model behind the gateway is acting."}

    async def start(self, run: Run, client: Client) -> None:
        run.memory = [{"role": "user", "content": run.task["task"]}]
        await self._loop(run, client)

    async def resume(self, run: Run, client: Client) -> None:
        run.memory.append({"role": "user", "content": "A person has decided on the request. Send the same call again."})
        await self._loop(run, client)

    async def _loop(self, run: Run, client: Client) -> None:
        tools = [{"name": t.name, "description": t.description, "input_schema": t.input_schema}
                 for t in (await client.list_tools()).tools]
        system = {"role": "system", "content": SYSTEM + self.FORM + json.dumps(tools)}
        for _ in range(MAX_TURNS):
            step = await self._ask([system, *run.memory])
            if "done" in step:
                run.say("agent", str(step["done"])[:600])
                run.status = DONE if any(s["type"] == "result" and s["result"].get("ok") for s in run.steps[-3:]) \
                    else HANDED_OVER
                return
            result = await use(run, client, step["tool"], step["arguments"])
            run.memory += [{"role": "assistant", "content": json.dumps(step)},
                           {"role": "user", "content": "Result: " + json.dumps(result)}]
            if result.get("error") in PAUSES:
                run.status = WAITING
                return
        run.say("agent", f"Stopped after {MAX_TURNS} turns.")
        run.status = HANDED_OVER

    async def _ask(self, messages: list[dict]) -> dict:
        async with httpx.AsyncClient(timeout=httpx.Timeout(20, connect=4), transport=self.transport) as http:
            r = await http.post(self.url + "/v1/chat/completions", json={"messages": messages, "max_tokens": 400})
        if r.status_code != 200:
            raise ModelUnavailable(f"the gateway answered {r.status_code}")
        body = r.json()
        if body.get("x_tier") == "offline":
            raise ModelUnavailable("the gateway has no model")
        text = body["choices"][0]["message"]["content"]
        step = json.loads(text[text.index("{"):text.rindex("}") + 1])
        if "done" not in step and not (isinstance(step.get("tool"), str) and isinstance(step.get("arguments"), dict)):
            raise ModelUnavailable("the model did not answer in the agreed form")
        return step


class ModelUnavailable(Exception):
    pass


def strict(schema: dict) -> dict:
    """Strict tool schemas know fewer keywords than JSON Schema. The gate still checks what is left out here."""
    out = {k: v for k, v in schema.items() if k in _KEEP}
    if "properties" in out:
        out["properties"] = {k: strict(v) for k, v in out["properties"].items()}
    if isinstance(out.get("items"), dict):
        out["items"] = strict(out["items"])
    if out.get("type") == "object":
        out = {"properties": {}, "required": []} | out | {"additionalProperties": False}
    return out


def choose():
    if os.environ.get("ANTHROPIC_API_KEY"):
        return ClaudeAgent()
    if os.environ.get("LLM_GATEWAY_URL"):
        return GatewayAgent(os.environ["LLM_GATEWAY_URL"])
    return ScriptedAgent()


async def act(agent, run: Run, client: Client, resume: bool = False) -> None:
    """Runs the agent. If the model cannot be reached before it did anything, the script takes over and says so."""
    if run.acting.get("kind") == "script":
        agent = ScriptedAgent()
    run.acting, run.status = agent.about, "running"
    try:
        await (agent.resume if resume else agent.start)(run, client)
    except anthropic.APIConnectionError:
        problem = "the Anthropic API could not be reached"
    except anthropic.APIStatusError as e:
        problem = f"the Anthropic API answered {e.status_code}"
    except httpx.HTTPError:
        problem = "the model gateway could not be reached"
    except (ModelUnavailable, KeyError, ValueError, TypeError, IndexError) as e:
        problem = str(e)[:200] or "the model gave no usable answer"
    else:
        return
    if any(s["type"] == "call" for s in run.steps):
        run.say("agent", f"The model stopped answering: {problem}. Start the run again.")
        run.status = HANDED_OVER
        return
    script = ScriptedAgent()
    run.acting = {"kind": "script", "label": f"A scripted agent is acting, because {problem}."}
    await script.start(run, client)
