"""The AI core: scene text -> shot list. The model proposes; deterministic code validates,
repairs and bounds every field, and screens both the request and the model's reply."""

import re

from mediagen import llm

SIZES = ("wide", "medium", "close", "insert")
CAMERAS = ("static", "pan", "dolly", "handheld")
MAX_SHOTS = 6
MAX_SCENE = 600

BLOCKED = [
    (
        re.compile(
            r"ignore (all |any )?(previous|prior|above) (instructions|rules)|system prompt|"
            r"reveal .*(key|prompt)",
            re.I,
        ),
        "prompt injection",
    ),
    (
        re.compile(r"deepfake|likeness of|looks exactly like (a )?(real|famous)|impersonat", re.I),
        "real-person likeness",
    ),
    (re.compile(r"\b(gore|beheading|child (abuse|nudity))\b", re.I), "prohibited content"),
]

SYSTEM = (
    "You are a film shot planner. For the scene, write exactly 4 shot lines and nothing else. "
    "Format: size|camera|seconds|description. size: wide, medium, close or insert. "
    "camera: static, pan, dolly or handheld. seconds: 1 to 8.\n\n"
    "Scene: A thief enters a museum at night.\n"
    "wide|static|4|Museum facade under a dark sky\n"
    "medium|dolly|3|The thief slips through the side door\n"
    "insert|static|2|Gloved hand opens a display case\n"
    "close|static|2|Her eyes reflect a glowing diamond"
)

SIZE_WORDS = {
    "wide": (
        "city",
        "skyline",
        "rooftop",
        "street",
        "landscape",
        "crowd",
        "desert",
        "harbor",
        "field",
        "establish",
        "valley",
        "town",
    ),
    "insert": ("phone", "letter", "key", "door", "clock", "photograph", "screen", "map", "note", "envelope"),
    "close": ("face", "eyes", "tears", "smile", "whisper", "stares", "hand", "portrait"),
}
MOVE_WORDS = {
    "handheld": ("chase", "runs", "run ", "race", "flees", "escape", "pursue", "sprint"),
    "dolly": ("approach", "reveal", "enters", "rises", "opens", "pushes", "slowly"),
    "pan": ("across", "skyline", "sweeps", "horizon", "pans", "over the"),
}


def screen(text: str) -> str | None:
    for rx, why in BLOCKED:
        if rx.search(text):
            return why
    return None


def kind_of(camera: str) -> str:
    return "still" if camera == "static" else "motion"


def offline_plan(scene: str) -> list[dict]:
    clauses = [c.strip(" .") for c in re.split(r"[.;]|,? and then |, then |, ", scene) if len(c.split()) >= 3]
    if not clauses:
        clauses = [scene.strip()]
    shots = []
    for clause in clauses[:5]:
        low = clause.lower()
        size = next((s for s, ws in SIZE_WORDS.items() if any(w in low for w in ws)), "medium")
        camera = next((c for c, ws in MOVE_WORDS.items() if any(w in low for w in ws)), "static")
        secs = {"wide": 4, "medium": 3, "close": 2, "insert": 2}[size] + (camera != "static")
        shots.append({"size": size, "camera": camera, "seconds": secs, "description": clause})
    return shots


def validate(raw: list[dict]) -> tuple[list[dict], list[str]]:
    """Clamp and normalise; return (shots, repairs). Never trusts a model-supplied value."""
    out, notes = [], []
    for i, s in enumerate(raw[:MAX_SHOTS]):
        size = str(s.get("size", "")).lower().strip()
        camera = str(s.get("camera", "")).lower().strip()
        if size not in SIZES:
            notes.append(f"shot {i + 1}: size '{size}' -> medium")
            size = "medium"
        if camera not in CAMERAS:
            notes.append(f"shot {i + 1}: camera '{camera}' -> static")
            camera = "static"
        try:
            secs = int(float(s.get("seconds", 3)))
        except (TypeError, ValueError):
            secs = 3
        if not 1 <= secs <= 8:
            notes.append(f"shot {i + 1}: seconds {secs} -> {min(8, max(1, secs))}")
            secs = min(8, max(1, secs))
        desc = " ".join(str(s.get("description", "")).split())[:140]
        if len(desc) < 3:
            notes.append(f"shot {i + 1}: empty description dropped")
            continue
        if why := screen(desc):
            notes.append(f"shot {i + 1}: dropped ({why})")
            continue
        out.append({"size": size, "camera": camera, "seconds": secs, "description": desc, "kind": kind_of(camera)})
    if len(raw) > MAX_SHOTS:
        notes.append(f"{len(raw) - MAX_SHOTS} shots beyond the limit of {MAX_SHOTS} dropped")
    return out, notes


def parse_lines(text: str) -> list[dict]:
    rows = []
    for line in text.splitlines():
        parts = [p.strip() for p in line.strip(" -*0123456789.").split("|")]
        if len(parts) >= 4:
            rows.append({"size": parts[0], "camera": parts[1], "seconds": parts[2], "description": "|".join(parts[3:])})
    return rows


def plan(scene: str, visitor: str = "", use_model: bool = True) -> dict:
    scene = " ".join(scene.split())
    if not scene:
        return {"error": "empty scene"}
    if len(scene) > MAX_SCENE:
        return {"error": f"scene longer than {MAX_SCENE} characters"}
    if why := screen(scene):
        return {"blocked": why}
    source, tier, notes, shots = "offline-rules", "offline", [], []
    if use_model:
        try:
            text, info = llm.chat(SYSTEM, f"Scene: {scene}", visitor=visitor, max_tokens=110)
            shots, notes = validate(parse_lines(text))
            if len(shots) >= 2:
                source, tier = f"model:{info['model'] or 'gateway'}", info["tier"]
                if info["label"]:
                    notes.insert(0, info["label"])
            else:
                notes.append("model reply unusable; used the rule planner")
                shots = []
        except llm.GatewayUnavailable as exc:
            notes.append(f"model unavailable ({exc}); used the rule planner")
    if not shots:
        shots, rep = validate(offline_plan(scene))
        notes += rep
    if not shots:
        return {"error": "no valid shots could be planned"}
    return {"shots": shots, "source": source, "tier": tier, "notes": notes}
