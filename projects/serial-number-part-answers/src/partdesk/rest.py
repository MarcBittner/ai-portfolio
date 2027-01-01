"""The parts system: a small REST API over the made-up catalog."""

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from .catalog import MACHINES, MODELS, PART_TYPES, PARTS, STOCK_OUTAGE_SLOT

router = APIRouter(prefix="/api/v1")


def problem(status: int, message: str) -> JSONResponse:
    return JSONResponse({"error": message}, status_code=status)


@router.get("/machines/{serial}")
def machine(serial: str):
    model = MACHINES.get(serial)
    if model is None:
        return problem(404, f"Serial number {serial[:20]} is not in the machine register.")
    return {"serial": serial, "model": model, "machine": MODELS[model]}


@router.get("/parts")
def parts(model: str, type: str):
    if model not in MODELS or type not in PART_TYPES:
        return problem(404, "No such machine model or part type.")
    return {"parts": [p.public() for p in PARTS.values() if p.model == model and p.part_type == type]}


@router.get("/parts/{part_number}")
def part(part_number: str):
    found = PARTS.get(part_number)
    if found is None:
        return problem(404, f"No part {part_number[:20]} in the catalog.")
    return found.public()


@router.get("/stock/{part_number}")
def stock(part_number: str):
    found = PARTS.get(part_number)
    if found is None:
        return problem(404, f"No part {part_number[:20]} in the catalog.")
    if (found.model, found.part_type) == STOCK_OUTAGE_SLOT:
        return problem(424, f"The warehouse system timed out for {part_number}. Stock is unknown.")
    return {"part_number": found.part_number, "on_hand": found.on_hand, "price_usd": found.price_usd}
