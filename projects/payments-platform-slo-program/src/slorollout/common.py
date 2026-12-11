def normalize_with(fields: list[dict], inp: dict) -> dict:
    out = {}
    for f in fields:
        v = inp[f["key"]]
        if f["type"] == "number":
            if isinstance(v, bool):
                raise ValueError(f["key"])
            v = float(v)
            if not f.get("min", float("-inf")) <= v <= f.get("max", float("inf")):
                raise ValueError(f"{f['key']} out of range")
        elif f["type"] == "select":
            if v not in f["options"]:
                raise ValueError(f"{f['key']} not an allowed value")
        else:
            v = str(v)[: f.get("max_len", 400)]
        out[f["key"]] = v
    return out
