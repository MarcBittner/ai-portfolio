"""Tools the agent may call. Reads never change anything; apply_action is the only write."""


def missing_audio(title: dict) -> list[str]:
    return [lang for lang in title["required_audio"] if lang not in title["audio"]]


def unlicensed(title: dict) -> list[str]:
    return [code for code, ok in title["rights"].items() if not ok]


def check_package(titles: dict, title_id: str) -> dict:
    t = titles[title_id]
    return {
        "missing_audio": missing_audio(t),
        "spare_audio": t["spare_audio"],
        "caption_offset_ms": t["caption_offset_ms"],
        "art_ratio": t["art_ratio"],
        "transcode": t["transcode"],
    }


def check_rights(titles: dict, title_id: str) -> dict:
    return {"unlicensed": unlicensed(titles[title_id])}


def apply_action(titles: dict, title_id: str, action: str) -> None:
    t = titles[title_id]
    if action == "attach_audio":
        t["audio"] += [a for a in t["spare_audio"] if a not in t["audio"]]
    elif action == "shift_captions":
        t["caption_offset_ms"] = 0
    elif action == "crop_artwork":
        t["art_ratio"] = "16:9"
    elif action == "retry_transcode":
        t["transcode"] = "ok"
    elif action == "hold_territory":
        for code in unlicensed(t):
            del t["rights"][code]
    # request_asset sends a message and changes nothing in the package.


def open_problems(title: dict) -> list[str]:
    out = [f"missing {a} audio" for a in missing_audio(title)]
    if abs(title["caption_offset_ms"]) > 500:
        out.append(f"captions off by {title['caption_offset_ms']} ms")
    if title["art_ratio"] != "16:9":
        out.append(f"key art is {title['art_ratio']}")
    if title["transcode"] != "ok":
        out.append("transcode not finished")
    out += [f"no rights in {c}" for c in unlicensed(title)]
    return out
