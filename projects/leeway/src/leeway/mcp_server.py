"""Three read-only tools a client's agent asks before it acts. None of them can answer deny."""
from typing import Literal

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import BaseModel

from . import gate


class Decision(BaseModel):
    action: Literal["approve", "route_to_person"]
    why: str
    missing: list[str]
    matched: list[str]


def create(datasets: dict) -> MCPServer:
    server = MCPServer("leeway", instructions="Ask check_case before acting. It answers approve or route_to_person. It never answers deny.")

    def pick(dataset: str):
        if dataset not in datasets:
            raise ToolError(f"Unknown dataset {dataset[:40]!r}. Use one of: {', '.join(datasets)}.")
        return datasets[dataset]

    @server.tool()
    def list_case_types(dataset: str = "dmhc") -> list[dict]:
        """Case types with their verdict: run_alone (an AI rule earned it), no_ai (approve without review: no AI needed), suggest, do_not or no_data."""
        return [{"case_type": t["type"], "name": t.get("label", t["type"]), "verdict": t["verdict"], "later_cases": t["later_cases"]}
                for t in pick(dataset).map["types"] if t["verdict"] != "no_data"]

    @server.tool()
    def get_rule(case_type: str, dataset: str = "dmhc") -> dict:
        """The tested rule for one case type, the questions to answer first, and its error record."""
        t = pick(dataset).types.get(case_type)
        if t is None:
            raise ToolError("Unknown case type. list_case_types gives the names.")
        no_ai = t["approve_every_case"]
        return {"case_type": case_type, "verdict": t["verdict"], "why": t["why"],
                "questions": [] if no_ai else [{"key": c["key"], "question": c["question"]} for c in t["criteria"]],
                "approve_when_any_of": [[]] if no_ai else t["rule_text"], "covered": t["covered"], "errors": len(t["errors"]), "floor": round(t["floor"], 3)}

    @server.tool()
    def check_case(case_type: str, answers: dict[str, str] | None = None, attributes: dict[str, str] | None = None, dataset: str = "dmhc") -> Decision:
        """May this new case be approved without a person? Answers map a question key to yes, no or unknown.
        Every question the rule uses must be answered yes or no, or the case goes to a person."""
        return Decision(**gate.check_case(pick(dataset).map, case_type, answers or {}, attributes or {}))

    return server
