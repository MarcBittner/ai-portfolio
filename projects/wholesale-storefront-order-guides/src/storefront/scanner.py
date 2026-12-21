from .catalog import BY_UPC


def scan(raw: str) -> dict:
    code = "".join(c for c in raw if c.isdigit())
    item = BY_UPC.get(code)
    if item is None:
        return {"ok": False, "error": f"unknown barcode {code or raw!r}"}
    return {"ok": True, "sku": item.sku, "name": item.name, "pack": item.pack}
