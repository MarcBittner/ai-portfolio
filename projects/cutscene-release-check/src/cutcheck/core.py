"""The checks. Code decides pass or fail; nothing here calls a model."""
import re
import textwrap

from .data import CAST, EPISODE, PLATFORMS, SHOTS, TAKES

FPS = 24
LENGTH_SLACK = 0.25
LOUDNESS_SLACK = 1.5
CROP_HALF = 0.158  # half the width of a 9:16 window cut from a 16:9 frame
CROP_MARGIN = 0.03
LINE_CHARS, LINES = 42, 2
CHECKS = ["continuity", "length", "picture", "sound", "captions", "framing"]
NAMES = {c: c.capitalize() for c in CHECKS}


class Bad(ValueError):
    def __init__(self, field, message):
        super().__init__(message)
        self.field = field


def _wrap(text):
    return textwrap.wrap(text, LINE_CHARS)


def check_shot(shot, edit, platform):
    sid, title, beat, people, caption = shot
    p = PLATFORMS[platform]
    key = edit.get("take") or "A"
    take = TAKES[sid][key]
    trim = edit.get("trim")
    seconds = min(take["seconds"], trim) if trim else take["seconds"]
    gain = edit.get("gain") or 0.0
    caption = caption if edit.get("caption") is None else edit["caption"].strip()
    crop = edit.get("crop") if edit.get("crop") is not None else 0.5
    out = []

    def add(check, ok, why, fix=""):
        out.append({"check": check, "ok": ok, "why": why, "fix": "" if ok else fix})

    missing = [f"{CAST[c]['name']}: {tag}" for c in people for tag in CAST[c]["must"] if tag not in take["seen"]]
    add("continuity", not missing, "missing " + ", ".join(missing) if missing else "cast matches the character sheet",
        "Use the other take or generate again. An edit cannot repair this.")
    drift = seconds - beat
    add("length", abs(drift) <= LENGTH_SLACK, f"{seconds:.1f} s for a {beat:.1f} s beat",
        "Trim it to the beat." if drift > 0 else "Too short to trim: use the other take or generate again.")
    sharp = take["width"] >= 1920 and take["height"] >= 1080 and take["fps"] == FPS
    add("picture", sharp, f"{take['width']}x{take['height']} at {take['fps']} fps",
        f"Needs 1920x1080 at {FPS} fps: use the other take or generate again.")
    loud = take["lufs"] + gain
    need = p["lufs"] - loud
    add("sound", abs(need) <= LOUDNESS_SLACK, f"{loud:.1f} LUFS, target {p['lufs']:.0f}",
        f"Change the gain by {need:+.1f} dB.")
    if caption:
        cps = len(caption) / seconds
        rows = len(_wrap(caption))
        ok = cps <= p["cps"] and rows <= LINES
        add("captions", ok, f"{cps:.0f} characters a second (limit {p['cps']}), {rows} line(s)",
            "Shorten the caption.")
    else:
        add("captions", True, "no caption")
    if p["vertical"] and people:
        off = abs(take["subject_x"] - crop)
        add("framing", off <= CROP_HALF - CROP_MARGIN,
            f"subject at {take['subject_x']:.0%} of the width, crop centred at {crop:.0%}",
            "Move the crop window onto the subject.")
    else:
        add("framing", True, "full frame kept" if not p["vertical"] else "no character to keep in frame")
    return {"id": sid, "title": title, "take": key, "beat": beat, "seconds": round(seconds, 3),
            "gain": round(gain, 1), "crop": crop, "caption": caption, "take_seconds": take["seconds"],
            "subject_x": take["subject_x"], "checks": out, "ok": all(c["ok"] for c in out)}


def clean_edits(edits):
    ids = {s[0] for s in SHOTS}
    for sid, e in edits.items():
        if sid not in ids:
            raise Bad(f"edits.{sid}", "no such shot")
        unknown = set(e) - {"take", "trim", "gain", "caption", "crop"}
        if unknown:
            raise Bad(f"edits.{sid}.{sorted(unknown)[0]}", "not an edit this tool knows")
        if e.get("take") not in (None, "A", "B"):
            raise Bad(f"edits.{sid}.take", "take is A or B")
        for name, low, high in (("trim", 0.5, 60), ("gain", -24, 24), ("crop", 0, 1)):
            v = e.get(name)
            if v is not None and (isinstance(v, bool) or not isinstance(v, (int, float)) or not low <= v <= high):
                raise Bad(f"edits.{sid}.{name}", f"{name} is a number from {low} to {high}")
        c = e.get("caption")
        if c is not None and (not isinstance(c, str) or len(c) > 200):
            raise Bad(f"edits.{sid}.caption", "caption is text of at most 200 characters")
    return edits


def _platform(platform):
    if platform not in PLATFORMS:
        raise Bad("platform", "platform is one of " + ", ".join(PLATFORMS))
    return platform


def review(platform, edits):
    _platform(platform)
    clean_edits(edits)
    shots = [check_shot(s, edits.get(s[0], {}), platform) for s in SHOTS]
    blockers = [f"{s['id']} {NAMES[c['check']].lower()}: {c['why']}" for s in shots for c in s["checks"] if not c["ok"]]
    return {"episode": EPISODE, "platform": platform, "shots": shots, "blockers": blockers,
            "ready": not blockers, "passing": sum(s["ok"] for s in shots), "total": len(shots),
            "seconds": round(sum(s["seconds"] for s in shots), 2),
            "cost": round(sum(TAKES[s["id"]][s["take"]]["cost"] for s in shots), 2)}


def safe_fixes(platform, edits):
    """Trim, gain and crop only. Which take to use and what a line says stay with the editor."""
    out = {sid: dict(e) for sid, e in edits.items()}
    for shot in review(platform, edits)["shots"]:
        sid, e = shot["id"], out.setdefault(shot["id"], {})
        bad = {c["check"] for c in shot["checks"] if not c["ok"]}
        if "length" in bad and shot["seconds"] > shot["beat"]:
            e["trim"] = shot["beat"]
        if "sound" in bad:
            e["gain"] = round(PLATFORMS[platform]["lufs"] - TAKES[sid][shot["take"]]["lufs"], 1)
        if "framing" in bad:
            e["crop"] = shot["subject_x"]
        if not e:
            del out[sid]
    return out


def compare(platform):
    """Every shot as generated, no edits: does prompt version B help, and what does it break?"""
    a, b = (review(platform, {s[0]: {"take": v} for s in SHOTS}) for v in "AB")
    rows, fixed, broken = [], [], []
    for x, y in zip(a["shots"], b["shots"], strict=True):
        bad_a = {c["check"] for c in x["checks"] if not c["ok"]}
        bad_b = {c["check"] for c in y["checks"] if not c["ok"]}
        fixed += [f"{x['id']} {c}" for c in CHECKS if c in bad_a - bad_b]
        broken += [f"{x['id']} {c}" for c in CHECKS if c in bad_b - bad_a]
        rows.append({"id": x["id"], "a": [c for c in CHECKS if c in bad_a], "b": [c for c in CHECKS if c in bad_b]})
    side = {k: {"passing": r["passing"], "total": r["total"], "cost": r["cost"],
                "cost_per_pass": round(r["cost"] / r["passing"], 2) if r["passing"] else None}
            for k, r in (("A", a), ("B", b))}
    if broken:
        verdict = f"Do not switch every shot to B: it fixes {len(fixed)} problem(s) and adds {len(broken)}."
    elif fixed:
        verdict = f"B fixes {len(fixed)} problem(s) and adds none."
    else:
        verdict = "B changes nothing these checks measure."
    return {"sides": side, "shots": rows, "fixed": fixed, "broken": broken, "verdict": verdict}


def timecode(seconds, sep=":"):
    frames = round(seconds * FPS)
    s, f = divmod(frames, FPS)
    h, s = divmod(s, 3600)
    m, s = divmod(s, 60)
    return f"{h:02d}:{m:02d}:{s:02d}{sep}{f:02d}"


def _srt_time(seconds):
    ms = round(seconds * 1000)
    s, ms = divmod(ms, 1000)
    m, s = divmod(s, 60)
    return f"00:{m:02d}:{s:02d},{ms:03d}"


def export(platform, edits, kind):
    if kind not in ("edl", "srt"):
        raise Bad("format", "format is edl or srt")
    r = review(platform, edits)
    if not r["ready"]:
        return r, None
    at, lines = 0.0, []
    if kind == "edl":
        lines = [f"TITLE: LANTERN LEDGER E03 {platform.upper()}", "FCM: NON-DROP FRAME", ""]
    n = 0
    for i, s in enumerate(r["shots"], 1):
        end = at + s["seconds"]
        if kind == "edl":
            lines.append(f"{i:03d}  {s['id'] + s['take']:<8} V     C        {timecode(0)} {timecode(s['seconds'])} "
                         f"{timecode(at)} {timecode(end)}")
            lines.append(f"* FROM CLIP NAME: {s['id']}_take{s['take']}.mov")
            if s["gain"]:
                lines.append(f"* GAIN {s['gain']:+.1f} DB")
            if PLATFORMS[platform]["vertical"]:
                lines.append(f"* CROP 9:16 CENTRE {s['crop']:.2f}")
        elif s["caption"]:
            n += 1
            lines += [str(n), f"{_srt_time(at)} --> {_srt_time(end)}", *_wrap(s["caption"]), ""]
        at = end
    return r, "\n".join(lines).rstrip() + "\n"


STAMP = re.compile(r"(\d{2}):(\d{2}):(\d{2})[,.](\d{3})\s*-->\s*(\d{2}):(\d{2}):(\d{2})[,.](\d{3})")


def check_srt(text, platform):
    """Checks captions a visitor pastes, by the same limits as the episode's own."""
    limit = PLATFORMS[_platform(platform)]["cps"]
    if not text.strip():
        raise Bad("srt", "paste at least one caption block")
    cues, last_end = [], 0.0
    for i, block in enumerate(re.split(r"\n\s*\n", text.replace("\r", "").strip()), 1):
        lines = [x.strip() for x in block.split("\n") if x.strip()]
        at = next((n for n, x in enumerate(lines[:2]) if STAMP.search(x)), None)
        if at is None or not lines[at + 1:]:
            raise Bad("srt", f"block {i}: needs a time line like 00:00:01,000 --> 00:00:03,000 and then text")
        g = [int(v) for v in STAMP.search(lines[at]).groups()]
        start, end = (g[k] * 3600 + g[k + 1] * 60 + g[k + 2] + g[k + 3] / 1000 for k in (0, 4))
        body = lines[at + 1:]
        problems = []
        if end <= start:
            problems.append("ends before it starts")
        else:
            cps = len(" ".join(body)) / (end - start)
            if cps > limit:
                problems.append(f"{cps:.0f} characters a second, limit {limit}")
        if start < last_end:
            problems.append("overlaps the caption before it")
        if len(body) > LINES:
            problems.append(f"{len(body)} lines, limit {LINES}")
        if any(len(x) > LINE_CHARS for x in body):
            problems.append(f"a line is over {LINE_CHARS} characters")
        last_end = max(last_end, end)
        cues.append({"n": i, "text": " / ".join(body), "problems": problems})
    return {"cues": cues, "bad": sum(bool(c["problems"]) for c in cues)}
