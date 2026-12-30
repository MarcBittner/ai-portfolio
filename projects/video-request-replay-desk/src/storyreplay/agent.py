"""A video agent in plain code: it plans a storyboard by calling tools and keeps a trace of every call.
Each change to the agent is a flag, so two versions run over the same requests."""
from pydantic import BaseModel, ConfigDict, Field

from .brief import WORDS_PER_SECOND, Brief, read


class Flags(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    carry_brief: bool = False
    fit_by_words: bool = False
    recover: bool = False
    punchy_hooks: bool = False


FLAG_TEXT = {
    "carry_brief": "Keep earlier asks after a follow-up message",
    "fit_by_words": "Set the script length from a word budget",
    "recover": "Try another voice when the voice tool fails",
    "punchy_hooks": "Add a sales hook to every scene",
}


class Scene(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(max_length=80)
    script: str = Field(max_length=2000)
    avatar: str = Field(max_length=40)
    voice: str | None = Field(default=None, max_length=60)
    visual: str = Field(max_length=120)


class Call(BaseModel):
    turn: int
    tool: str
    given: str
    got: str
    ok: bool = True


VOICES = {"English": ["Harper (studio)", "Rowan (conversational)"], "Spanish": ["Lucia (conversational)"]}
# The studio voice list has no Spanish voice, so asking it first is the failure an agent has to recover from.
FIRST_STYLE = {"English": "Harper (studio)", "Spanish": "Mateo (studio)"}
AVATARS = ["Presenter A", "Presenter B"]
TEXT = {
    "English": {
        "open": "Welcome. This short video is about {topic}.",
        "point": "Next, {point}. Here is what it means for you and what to do about it.",
        "pad": "Take a moment to think about how this shows up in your own work.",
        "close": "That is the short version of {topic}. Ask your team lead if anything is unclear.",
        "hook": "Act now for a limited-time offer with special pricing.",
    },
    "Spanish": {
        "open": "Bienvenidos. Este video corto trata sobre {topic}.",
        "point": "Ahora, {point}. Esto es lo que significa para usted y lo que debe hacer.",
        "pad": "Piense un momento en cómo aparece esto en su propio trabajo.",
        "close": "Esta es la versión corta de {topic}. Pregunte a su equipo si algo no queda claro.",
        "hook": "Actúe ahora: oferta por tiempo limitado con special pricing.",
    },
}


def words(text: str) -> int:
    return len(text.split())


def _plan(brief: Brief, flags: Flags, turn: int, trace: list[Call]) -> list[Scene]:
    text = TEXT[brief.language]
    scripts = [("Opening", text["open"].format(topic=brief.topic))]
    scripts += [(point[:1].upper() + point[1:], text["point"].format(point=point)) for point in brief.must]
    scripts.append(("Close", text["close"].format(topic=brief.topic)))
    trace.append(Call(turn=turn, tool="plan_storyboard", given=f"{len(brief.must)} points, {brief.seconds} s",
                      got=f"{len(scripts)} scenes"))

    voice = FIRST_STYLE[brief.language]
    found = voice in VOICES[brief.language]
    trace.append(Call(turn=turn, tool="choose_voice", given=f"{brief.language}: {voice}",
                      got=voice if found else "error: no such voice for this language", ok=found))
    if not found:
        voice = None
        if flags.recover:
            voice = VOICES[brief.language][0]
            trace.append(Call(turn=turn, tool="choose_voice", given=f"any {brief.language} voice", got=voice))

    scripts = [[title, body] for title, body in scripts]
    if flags.punchy_hooks:
        for part in scripts:
            part[1] += " " + text["hook"]
    if not flags.fit_by_words:
        # The live agent pads by scene, whatever length was asked for.
        for part in scripts:
            part[1] += (" " + text["pad"]) * 2
    else:
        budget = round(brief.seconds * WORDS_PER_SECOND)
        i = 0
        while sum(words(b) for _, b in scripts) + words(text["pad"]) <= budget * 1.08 and i < 60:
            scripts[i % len(scripts)][1] += " " + text["pad"]
            i += 1
    total = sum(words(b) for _, b in scripts)
    trace.append(Call(turn=turn, tool="write_script", given=f"{brief.language}, about {brief.topic}",
                      got=f"{total} words, about {round(total / WORDS_PER_SECOND)} s"))

    frame = "9:16" if brief.vertical else "16:9"
    scenes = [Scene(title=t, script=b, avatar=AVATARS[0], voice=voice, visual=f"{frame} title card: {t}")
              for t, b in scripts]
    trace.append(Call(turn=turn, tool="choose_visuals", given=frame, got=f"{len(scenes)} visuals"))
    return scenes


def run(messages: list[str], flags: Flags) -> dict:
    """The first message is the request; each later one changes the video."""
    trace: list[Call] = []
    asked, _ = read(messages[0])
    used = asked
    scenes = _plan(used, flags, 1, trace)
    for turn, message in enumerate(messages[1:], start=2):
        asked, changed = read(message, asked)
        used, _ = read(message, used)
        if not flags.carry_brief:
            # The live agent plans again from the newest message and the topic alone.
            used, _ = read(message, Brief(topic=used.topic, seconds=used.seconds))
        trace.append(Call(turn=turn, tool="read_follow_up", given=message[:120],
                          got="changes: " + (", ".join(changed) or "nothing I can act on")))
        scenes = _plan(used, flags, turn, trace)
    return {"asked": asked, "scenes": scenes, "trace": trace}
