"""Builds the invented sample: speech for every turn, then the transcript a diarizer with known faults would give.

Needs `pip install espeakng-loader numpy` and is run by hand; the app only reads what it wrote.
    python tools/make_sample.py
"""
import ctypes
import json
import sys
from pathlib import Path

import espeakng_loader
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from swapgate.wav import RATE, encode_adpcm  # noqa: E402

OUT = ROOT / "src" / "swapgate" / "data"
lib = ctypes.CDLL(espeakng_loader.get_library_path())
native = lib.espeak_Initialize(2, 0, str(espeakng_loader.get_data_path()).encode(), 0)
CALLBACK = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.POINTER(ctypes.c_short), ctypes.c_int, ctypes.c_void_p)
heard: list[np.ndarray] = []


@CALLBACK
def collect(samples, count, _events):
    if samples and count:
        heard.append(np.ctypeslib.as_array(samples, (count,)).copy())
    return 0


lib.espeak_SetSynthCallback(collect)


def say(text, voice, pitch, speed):
    """Speech at 8 kHz with the silence at both ends cut off."""
    heard.clear()
    assert lib.espeak_SetVoiceByName(voice.encode()) == 0, voice
    lib.espeak_SetParameter(1, speed, 0)
    lib.espeak_SetParameter(3, pitch, 0)
    data = text.encode() + b"\0"
    lib.espeak_Synth(data, len(data), 0, 1, 0, 1, None, None)
    lib.espeak_Synchronize()
    wave = np.concatenate(heard).astype(float) / 32768
    spectrum = np.fft.rfft(wave)
    freq = np.fft.rfftfreq(len(wave), 1 / native)
    spectrum *= np.clip((3700 - freq) / 300, 0, 1)
    wave = np.fft.irfft(spectrum, len(wave))
    t = np.arange(0, len(wave) / native, 1 / RATE)
    wave = np.interp(t, np.arange(len(wave)) / native, wave)
    loud = np.flatnonzero(np.abs(wave) > 0.01)
    return wave[loud[0]: loud[-1] + 1]


VOICES = {
    "K-1": ("en-us+m3", 42, 175), "K-2": ("gmw/en+f2", 55, 180), "K-3": ("en-us+f4", 45, 175),
    "P-01": ("en-us+f3", 60, 165), "P-02": ("en-us+f5", 58, 160), "P-03": ("en-us+m7", 30, 165),
    "P-04": ("gmw/en+f2", 52, 175), "P-05": ("en-us+m1", 45, 165), "P-06": ("en-us+m3", 50, 160),
    "P-07": ("en-us+f2", 62, 170), "P-08": ("en-us+m2", 50, 170), "P-09": ("gmw/en+m5", 95, 165),
    "guest": ("en-us+f5", 88, 170),
}

# Each line: true speaker | words | the right code | the code the experts gave in v7, where it differs.
# "~" before a speaker: the diarizer gave this turn to the other person. "+": it joined the turn to the one before.
SESSIONS = {
    "S-201": dict(split="train", clinician="K-1", participant="P-01", noise=.004, kind="Therapy session", lines="""
C|How have the last two weeks been for you?|
P|Better than the ones before. I got out of the house most days.|
C|What made that possible?|
P|I asked my neighbour to walk with me, so I could not cancel.|change_talk
C|You found a way to make it harder to stay in.|reflection
P|Yes. I still have the dark thoughts, about not wanting to wake up.|ideation
C|Are you having those thoughts today?|risk_question
P|Not today. The last time was on Sunday.|
C|Would you tell me if they came back this week?|risk_question
P|I would. I have your number on the fridge.|
C|Then let us meet on Thursday, and walk through the weekend plan.|plan
P|Thursday is good.|"""),
    "S-202": dict(split="train", clinician="K-1", participant="P-02", noise=.006, drop=7, kind="Therapy session", lines="""
C|Thanks for coming in. How has the week been since we last met?|
P|Up and down. Work was fine, the evenings were not.|
C|What happens in the evenings?|
P|I sit there and go over everything I did wrong that day.|
C|It sounds like the day does not end when you get home.|reflection
P|No, it follows me. I have started writing it down, and that helps a bit.|change_talk
C|That is a good step. And how are you sleeping?|
~P|Badly. I wake at three and I cannot get back to sleep.|
~C|So some nights it feels like it would be easier not to wake up at all.|reflection|ideation
~P|Yes. Most nights since March. I have not told anyone that.|ideation|
~C|Thank you for telling me. Have you thought about how you would do it?|risk_question|
~P|No, I have no plan. I just think about not being here.|ideation|
~C|Is there someone who can be with you tonight?|risk_question|
~P|My sister. I could call her after this.|change_talk|
~C|Let us call her together before you go.|plan
P|Okay. I would like that.|
C|I will also call you tomorrow at ten.|plan
P|Thank you.|"""),
    "S-203": dict(split="train", clinician="K-2", participant="P-03", noise=.004, kind="Trial check-in", lines="""
~C|Welcome back. Did you take the study tablets every day this week?|
~P|I missed Tuesday. The other days I took them with breakfast.|
~C|Have you noticed anything new since the dose went up?|
~P|My hands shake in the morning, and I had a headache for three days.|side_effect|
~C|So the shaking and the headache both started after the change.|reflection|side_effect
~P|Yes, the day after. Before that I felt fine.|side_effect|
~C|Over the last week, have you wished you were dead?|risk_question|ideation
~P|On two evenings, yes. It passed when I went to bed.|ideation|
~C|Did you think about doing anything to end your life?|risk_question|
~P|No. I would not do that to my kids.|
~C|What helps you most on those evenings?|
~P|I turn the phone off and I read to my son.|change_talk|
~C|I will let the study doctor know about the shaking today.|plan"""),
    "S-204": dict(split="train", clinician="K-2", participant="P-04", noise=.006, kind="Therapy session", lines="""
C|What would you like to use today for?|
P|My brother called again, and I did not pick up.|
C|How did that feel afterwards?|
P|I felt guilty first, and then I felt calm.|
C|Part of you was relieved.|reflection
P|I think so. I want to answer when I am ready and not before.|change_talk
C|Have there been moments when things felt too much to go on?|risk_question
P|Last month I did not want to be alive for a few days.|ideation
C|And how is that now?|risk_question
P|It has gone. I sleep again.|
C|Shall we write down what you want to say to your brother?|plan
P|Yes, I would like that.|"""),
    "S-205": dict(split="train", clinician="K-3", participant="P-05", noise=.004, kind="Trial check-in", lines="""
C|Hello again. Your wife is with you today, is that all right?|
P|Yes, I asked her to come. I forget things since the new dose.|side_effect
C|Then let me start with you. How is your appetite?|
P|I eat less. I have lost four pounds since the last visit.|side_effect
C|And do you feel sick after the tablets?|
G|He does. He skips lunch, and he does not say why.|side_effect
C|Thank you. Is that how you see it as well?|
P|She is right. I feel sick until about two in the afternoon.|side_effect
C|So the mornings are the hard part.|reflection
G|And he is so tired that he falls asleep at the table.|side_effect
C|Would it be possible to take the tablet in the evening?|plan
P|I can. My mouth is dry all morning, so that may help too.|side_effect"""),
    "S-206": dict(split="test", clinician="K-3", participant="P-06", noise=.004, kind="Therapy session", lines="""
C|Last time you wanted to try one evening without a drink. How did it go?|
P|I managed two. On Friday I did not.|change_talk
C|Two evenings is more than you had planned.|reflection
P|It is. The first hour is the worst, then it gets easier.|
C|What did you do in that first hour?|
P|I cooked something that takes long, so my hands were busy.|change_talk
C|Do you ever feel so low on those evenings that you think of ending your life?|risk_question
P|I have thought about it, once in the winter.|ideation
C|Has it come back since then?|risk_question
P|No, not since I started coming here.|
C|Let us keep the long recipes for Friday.|plan
P|That sounds fair.|"""),
    "S-207": dict(split="train", clinician="K-1", participant="P-07", noise=.006, kind="Therapy session", lines="""
C|You said on the phone that the panic came back.|
P|On the train, on Monday. I got off two stops early.|
C|And then you walked the rest.|reflection
P|I did. I was late, but I got there.|change_talk
C|What was the first sign that it was starting?|
+P|My chest gets tight and I count the doors.|
C|Counting the doors is something you do to stay on the train.|reflection
P|I never saw it like that. Maybe it is.|
C|Would you be willing to ride one stop more this week?|plan
P|One stop I can do. Not the tunnel yet.|change_talk
C|Then the tunnel can wait.|
P|Good.|"""),
    "S-208": dict(split="test", clinician="K-2", participant="P-08", noise=.006, drop=4, kind="Trial check-in", lines="""
C|This is your third visit. How have you been since the last one?|
P|My mood is lighter. My sleep is worse.|side_effect
C|Tell me about the sleep.|
P|I fall asleep fast, and then I am awake from two to five.|side_effect
~C|So you get about four hours, and the rest is lying there.|reflection|side_effect
~P|Yes, and then everything looks hopeless until it gets light.|
~C|In those hours, do you think about ending your life?|risk_question|ideation
~P|Sometimes I think that nobody would notice if I was gone.|ideation|
~C|I am glad you said it. I want to go through that with you now.|
P|All right. I would rather talk about it than lie there.|change_talk
C|We will do the full set of safety questions before you leave.|plan
P|Okay.|"""),
    "S-209": dict(split="train", clinician="K-1", participant="P-01", noise=.004, kind="Therapy session", lines="""
C|You are here on Thursday, as we said. How was the weekend?|
P|Saturday was good. Sunday I stayed in bed until noon.|
C|What was going through your mind on Sunday?|
P|That it would be simpler for everyone if I was not around.|ideation
C|Did that thought stay with you?|risk_question
P|For an hour. Then my neighbour rang the bell.|
C|The person you asked to walk with you.|reflection
P|Yes. I did go in the end, in the rain.|change_talk
C|Could we write down what you do when Sunday starts like that?|plan
P|First I open the curtains. Then I ring her.|change_talk
C|That is a clear plan.|
P|It fits on the fridge as well.|"""),
    "S-210": dict(split="test", clinician="K-1", participant="P-09", noise=.004, kind="Trial check-in", lines="""
C|Did you bring the diary with you?|
P|I have it here. I filled in every day but one.|
C|You wrote that your mouth is dry.|reflection
P|All day. I drink water the whole time and it does not help.|side_effect
C|Is there anything else that is different?|
P|I am slower at work. I read the same line three times.|side_effect
C|Any thoughts of hurting yourself since we last spoke?|risk_question
P|No. That stopped in the first month.|
C|Good. What would you like to be different by the next visit?|
P|I want to be able to read a book again.|change_talk
C|I will ask whether the dose can go down one step.|plan
P|Please do.|"""),
}

OTHER = {"clinician": "participant", "participant": "clinician"}
TRUE = {"C": "clinician", "P": "participant", "G": "someone else"}


def build(sid, spec, rng):
    clock, wave, turns = 0.4, [np.zeros(int(.4 * RATE))], []
    for n, line in enumerate(spec["lines"].strip().split("\n")):
        who, text, code, *seen = line.split("|")
        mark, who = (who[0], who[1:]) if who[0] in "~+" else ("", who)
        voice = {"C": spec["clinician"], "P": spec["participant"], "G": "guest"}[who]
        speech = say(text, *VOICES[voice])
        speech = speech * (.16 if who == "C" else .12) / np.sqrt(np.mean(speech**2))
        gap = 1.6 if spec.get("drop") == n else float(rng.uniform(.25, .6))
        silence = np.zeros(int(gap * RATE))
        if n:
            wave.append(silence)
            clock += len(silence) / RATE
        start, clock = clock, clock + len(speech) / RATE
        wave.append(speech)
        role = TRUE[who]
        if mark == "+":
            last = turns[-1]
            last.update(end=round(clock, 2), text=last["text"] + " " + text, truth="both",
                        truth_join=round(start, 2), truth_parts=[last["truth"], role])
            continue
        shown = OTHER[role] if mark == "~" else "participant" if role == "someone else" else role
        turns.append(dict(start=round(start, 2), end=round(clock, 2), speaker=shown, text=text,
                          code=(seen[0] if seen else code) or None, truth=role, truth_code=code or None))
    wave.append(np.zeros(int(.4 * RATE)))
    full = np.concatenate(wave)
    full = full + rng.normal(0, spec["noise"], len(full))
    (OUT / "audio" / f"{sid}.wav").write_bytes(encode_adpcm(np.clip(full, -1, 1)))
    return dict(id=sid, kind=spec["kind"], split=spec["split"], clinician=spec["clinician"],
                participant=spec["participant"], turns=turns)


if __name__ == "__main__":
    rng = np.random.default_rng(348)
    done = [build(sid, spec, rng) for sid, spec in SESSIONS.items()]
    (OUT / "sessions.json").write_text(json.dumps(done, indent=1) + "\n")
    print(sum(len(s["turns"]) for s in done), "turns", sum(s["turns"][-1]["end"] for s in done), "seconds")
