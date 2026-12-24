"""Three Pydantic AI agents whose model calls and tool calls are checkpointed.

A playbook fixes the order of tools. The model writes the SQL, the patch and the report, and code checks
each one before it is used.
"""
import asyncio
import json
import re

from pydantic_ai import Agent, ModelResponse, RunContext, TextPart, ToolCallPart, ToolReturnPart
from pydantic_ai.capabilities import Instrumentation
from pydantic_ai.mcp import MCPToolset
from pydantic_ai.messages import ModelMessagesTypeAdapter
from pydantic_ai.models.function import AgentInfo, FunctionModel
from pydantic_ai.models.instrumented import InstrumentationSettings

from . import creds, llm, repo, sandbox, telemetry, tracing

REFERENCE_SQL = ("SELECT service, deploy, COUNT(*) AS errors, MIN(trace_id) AS example_trace, "
                 "MAX(duration_ms) AS worst_ms FROM spans WHERE status='error' "
                 "GROUP BY service, deploy ORDER BY errors DESC")
KINDS = {
    "sre-investigator": "Checkout errors rose after the last deploy. Find out why and file an issue.",
    "issue-fixer": "Orders without a coupon crash. Fix checkout/pricing.py and open a pull request.",
    "findings": "Review reports/exporter.py for security defects and file an issue.",
}


def _clean_code(text: str) -> str:
    fenced = re.search(r"```(?:\w+)?\n(.*?)```", text, re.S)
    return (fenced.group(1) if fenced else text).strip() + "\n"


def check_sql(tenant: str, proposed: str | None) -> tuple[str, str]:
    if proposed:
        sql = _clean_code(proposed).strip().rstrip(";")
        try:
            found = telemetry.query(tenant, sql)
            if found and "checkout" in json.dumps(found):
                return sql, "model SQL ran read-only and returned the failing service"
            return REFERENCE_SQL, "model SQL ran but missed the failing service; reference query used"
        except Exception as exc:
            return REFERENCE_SQL, f"model SQL rejected ({str(exc)[:80]}); reference query used"
    return REFERENCE_SQL, "reference query"


def check_report(report: str | None, evidence: str, fallback: str) -> tuple[str, str]:
    """A report may only cite trace ids and line numbers that are in the evidence."""
    if not report:
        return fallback, "reference text"
    ids = set(re.findall(r"\b[a-z]{2}-\d{4}\b", report))
    lines = set(re.findall(r"\bline (\d+)", report, re.I))
    unknown = sorted(i for i in ids if i not in evidence)
    unknown += sorted(f"line {n}" for n in lines if f"line {n}" not in evidence)
    if unknown:
        cited = ", ".join(unknown)
        return fallback, f"model text rejected: cites {cited}, not in evidence; reference text used"
    if not (ids or lines or "pricing.py" in report or "exporter.py" in report):
        return fallback, "model text rejected: cites no evidence; reference text used"
    return report, "model text; every citation found in the evidence"


def check_patch(proposed: str | None) -> tuple[str, str, dict]:
    """The model's patch is untrusted code: it is only accepted if the tests pass inside the sandbox."""
    if proposed:
        code = _clean_code(proposed)
        result = sandbox.run(repo.TEST, {"pricing.py": code})
        if result["verdict"] == "ok":
            return code, "model patch passed the tests in the sandbox", result
        note = f"model patch rejected: {result['verdict']} in the sandbox; reference patch used"
    else:
        note = "reference patch"
    return repo.FIXED, note, sandbox.run(repo.TEST, {"pricing.py": repo.FIXED})


def playbook(kind: str, tenant: str, turn: int, seen: dict[str, str], visitor: str):
    """Return (response part, checks) for model turn `turn`. `seen` holds earlier tool results."""
    def call(name, **args):
        return ToolCallPart(name, args, tool_call_id=f"call-{turn}")

    if kind == "sre-investigator":
        if turn == 0:
            text, meta = llm.ask(
                "Reply with one SQLite SELECT statement and nothing else.",
                "Table spans(trace_id, service, name, duration_ms, status, deploy). status is 'ok' or "
                "'error'. Count error rows by service and deploy, with MIN(trace_id) as example_trace, "
                "highest count first.", 120, visitor)
            sql, note = check_sql(tenant, text)
            return call("query_telemetry", sql=sql), {**meta, "check": note, "proposed": text}
        if turn == 1:
            return call("read_file", path="checkout/pricing.py"), None
        if turn == 2:
            return call("run_in_sandbox", code=repo.TEST), None
        if turn == 3:
            evidence = "\n".join(seen.values())
            top = json.loads(seen["query_telemetry"])[0]
            fallback = (f"{top['service']} has {top.get('errors', 'many')} errors on deploy "
                        f"{top.get('deploy', '?')} (example trace {top.get('example_trace', '?')}). "
                        "order_total in pricing.py reads coupon['amount'] when coupon is None.")
            text, meta = llm.ask(
                "You are an SRE. Write two short sentences: the cause and the evidence. Quote only "
                "trace ids that appear in the data.",
                f"Telemetry: {seen['query_telemetry'][:500]}\nFile pricing.py:\n{repo.BUGGY}", 110, visitor)
            body, note = check_report(text, evidence + " pricing.py", fallback)
            return (call("open_issue", title="checkout errors after deploy", body=body),
                    {**meta, "check": note, "proposed": text})
    elif kind == "issue-fixer":
        if turn == 0:
            return call("read_file", path="checkout/pricing.py"), None
        if turn == 1:
            return call("run_in_sandbox", code=repo.TEST), None
        if turn == 2:
            text, meta = llm.ask(
                "Reply with the corrected Python function only, no explanation.",
                f"This crashes with TypeError when coupon is None:\n{repo.BUGGY}", 110, visitor)
            patch, note, tested = check_patch(text)
            return (call("open_pull_request", title="handle orders without a coupon", patch=patch,
                         tests=tested["output"].strip()[-200:]), {**meta, "check": note, "proposed": text})
    else:
        if turn == 0:
            return call("read_file", path="reports/exporter.py"), None
        if turn == 1:
            return call("run_in_sandbox", code=repo.SCAN), None
        if turn == 2:
            scan = json.loads(seen["run_in_sandbox"])["output"]
            text, meta = llm.ask(
                "You are a security reviewer. Write two short sentences. Refer to lines as 'line N' and "
                "only use the lines listed.", f"Scanner output for exporter.py:\n{scan}", 110, visitor)
            body, note = check_report(text, scan + " exporter.py", "exporter.py: " + scan.strip())
            return (call("open_issue", title="unsafe deserialization and SQL concatenation", body=body),
                    {**meta, "check": note, "proposed": text})
    return TextPart(f"Done. {seen.get('open_issue') or seen.get('open_pull_request')}"), None


async def execute(store, run: dict, owner: str, crash) -> dict:
    run_id, kind, tenant = run["id"], run["kind"], run["tenant"]
    options = run["options"] if isinstance(run["options"], dict) else json.loads(run["options"])
    kill = options.get("kill") if run["attempts"] == 1 else None
    token = creds.mint(run_id, tenant, creds.SCOPES[kind])
    provider = tracing.provider(store, run_id)
    tracer = provider.get_tracer("runplane")

    def replayed(key: str):
        saved = store.step(run_id, key)
        if saved is not None:
            with tracer.start_as_current_span(f"replay {key}") as span:
                span.set_attribute("runplane.replayed", True)
        return saved

    def model(messages, info: AgentInfo) -> ModelResponse:
        turn = sum(isinstance(m, ModelResponse) for m in messages)
        saved = replayed(f"model:{turn}")
        if saved:
            return ModelMessagesTypeAdapter.validate_python(saved["message"])[0]
        seen = {p.tool_name: p.content if isinstance(p.content, str) else json.dumps(p.content)
                for m in messages for p in m.parts if isinstance(p, ToolReturnPart)}
        part, checks = playbook(kind, tenant, turn, seen, options.get("visitor", ""))
        response = ModelResponse(parts=[part])
        store.save_step(run_id, f"model:{turn}", "model", {
            "message": ModelMessagesTypeAdapter.dump_python([response], mode="json"), "llm": checks,
            "calls": getattr(part, "tool_name", "final answer")}, owner)
        return response

    async def checkpoint(ctx: RunContext, name: str, args: dict, produce, point: str | None = None):
        key = f"tool:{ctx.tool_call_id}"
        saved = replayed(key)
        if saved:
            return saved["output"]
        output = await produce()
        if point and kill == point:
            store.event(run_id, f"SIGKILL on {owner} after {name}, before its checkpoint")
            crash()
        store.save_step(run_id, key, "tool", {"tool": name, "args": args, "output": output}, owner)
        return output

    async def through_mcp(ctx, call_tool, name, args):
        async def produce():
            result = await call_tool(name, args)
            return result if isinstance(result, str) else json.dumps(result)
        return await checkpoint(ctx, name, args, produce, "query")

    def effect(ctx: RunContext, scope: str, name: str, body: dict):
        async def produce():
            creds.check(token, scope, tenant)
            # keyed on run and call, so a retry after a crash cannot file twice
            new = store.effect(f"{run_id}:{ctx.tool_call_id}", run_id, {"kind": name, **body})
            if not new:
                store.event(run_id, f"{name} already applied by an earlier attempt; not repeated")
            return f"{name} recorded: {body['title']}"
        return checkpoint(ctx, name, body, produce, "effect")

    agent = Agent(
        FunctionModel(model, model_name="gateway-playbook"), name=kind,
        toolsets=[MCPToolset(telemetry.server(token, tenant), process_tool_call=through_mcp)]
        if kind == "sre-investigator" else [],
        capabilities=[Instrumentation(InstrumentationSettings(tracer_provider=provider))])

    @agent.tool
    async def read_file(ctx: RunContext, path: str) -> str:
        async def produce():
            creds.check(token, "repo:read", tenant)
            return repo.FILES[path]
        return await checkpoint(ctx, "read_file", {"path": path}, produce)

    @agent.tool
    async def run_in_sandbox(ctx: RunContext, code: str) -> str:
        async def produce():
            creds.check(token, "sandbox:exec", tenant)
            files = {"pricing.py": repo.BUGGY, "exporter.py": repo.EXPORTER}
            result = await asyncio.to_thread(sandbox.run, code, files)
            if result["verdict"] == sandbox.NOT_RUN:
                raise RuntimeError(result["output"])
            return json.dumps({k: result[k] for k in ("verdict", "exit_code", "output", "layers", "ms")})
        return await checkpoint(ctx, "run_in_sandbox", {"code": code}, produce, "sandbox")

    @agent.tool
    async def open_issue(ctx: RunContext, title: str, body: str) -> str:
        return await effect(ctx, "issues:write", "open_issue", {"title": title, "body": body})

    @agent.tool
    async def open_pull_request(ctx: RunContext, title: str, patch: str, tests: str) -> str:
        return await effect(ctx, "pulls:write", "open_pull_request",
                            {"title": title, "body": patch, "tests": tests})

    result = await agent.run(KINDS[kind])
    return {"answer": result.output}
