"""The MCP server: one tool, property_answer, with an input and an output schema."""

from mcp import types
from mcp.server.lowlevel import Server

from . import engine

TOOL = "property_answer"
QUESTION_KIND = "size_owner_cleanup"


def _obj(**properties) -> dict:
    return {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}


def _list(items: dict) -> dict:
    return {"type": "array", "items": items}


TEXT, NUMBER, COUNT, FLAG = {"type": "string"}, {"type": "number"}, {"type": "integer"}, {"type": "boolean"}
FACT = {"record": TEXT, "source": TEXT, "date": TEXT, "text": TEXT, "written": TEXT}
BLOCK = _obj(says=TEXT, facts=_list(_obj(**FACT)))
UNUSED = _obj(**FACT, reason=TEXT)
ROW = _obj(record=TEXT, written=TEXT, pair=TEXT, kind=TEXT, who={"enum": ["code", "small", "large", "nobody"]}, model=TEXT,
           verdict=TEXT, proof=TEXT, tokens_in=COUNT, tokens_out=COUNT, cents=NUMBER, code_ms=NUMBER)
ENTRY = {"type": ["object", "null"]}

INPUT_SCHEMA = _obj(
    kind={"const": QUESTION_KIND},
    address={"type": "string", "maxLength": 80},
    bar={"enum": list(engine.BARS), "description": "Wrong matches in 100 a model may have before it loses the work"},
)
OUTPUT_SCHEMA = _obj(
    address=TEXT, question=TEXT, bar={"enum": list(engine.BARS)}, tax=BLOCK, listing=BLOCK, cleanup=BLOCK,
    areas_differ=FLAG, not_used=_list(UNUSED), open=_list(UNUSED),
    totals=_obj(questions=COUNT, wrong_used=COUNT, left_open=COUNT, cents_per_100=NUMBER),
    how=_obj(rows=_list(ROW), cents=NUMBER, tokens_in=COUNT, tokens_out=COUNT),
    proof=_list(_obj(kind=TEXT, label=TEXT, small=ENTRY, large=ENTRY)),
)

server = Server("same-address-which-building", version="0.1.0")


@server.list_tools()
async def list_tools() -> list:
    return [types.Tool(
        name=TOOL,
        description="Size, owner and cleanup cases of one building, from three made-up public sources. "
                    "Says which records it used, which it did not, and which it could not settle.",
        inputSchema=INPUT_SCHEMA,
        outputSchema=OUTPUT_SCHEMA,
        annotations=types.ToolAnnotations(readOnlyHint=True),
    )]


@server.call_tool()
async def call_tool(name: str, arguments: dict) -> dict:
    if name != TOOL:
        raise ValueError("Unknown tool")
    return engine.answer(arguments["address"], arguments["bar"])
