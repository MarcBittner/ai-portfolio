"""An invented study: 1,000 people, two panels, three conversations each, random order of survey and interview."""
from __future__ import annotations

import random
from functools import lru_cache

CODEBOOK = """\
listened | Not being listened to | asked | \
didn't listen; doesn't listen; don't listen; never listened; not listened to; nobody listens; \
brushed off; brushed me off; talked over me; dismiss*; all in my head; wouldn't hear
mistake | A past mistake | asked | wrong diagnosis; misdiagnos*; missed it; missed the; got it wrong; \
got it badly wrong; wrong dose; mistake*; made it up
cost | Cost or surprise bills | asked | surprise bill*; bill*; cost*; charge*; afford; copay; out of pocket
conflict | Advice that keeps changing | asked | keeps changing; keep changing; changed their minds; \
change their minds; contradict*; one week it's; different answer*; back and forth
rushed | Too little time | asked | rushed; ten minutes; five minutes; in and out; no time; watching the clock; hurry; \
too little time
privacy | What happens to my data | asked | privacy; my data; my records; who sees; health data; sold to
money | Profit comes first | asked | profit*; making money; make money; kickback*; paid by; drug compan*; sponsor*
treated | Treated worse because of who I am | asked | because of my accent; because of my skin; the way I look; \
people like me; because I'm on medicaid; because of who I am; judged me
politics | Political influence | asked | politic*; whoever is in office; the administration; elected; lobby*
family | What happened to someone close | not asked | my mother; my mom; my dad; my father; my brother; my sister; \
my wife; my husband; my grandmother
"""

TOPICS = {
    "Doctors and nurses": "When you think about the doctors and nurses you have dealt with, what makes you trust "
                          "them less?",
    "Health agencies": "Thinking about public health agencies, what makes you trust what they say less?",
    "AI in healthcare": "If AI were used in your own care, what would make you trust it less?",
}
D, H, M = TOPICS

LINES = {
    "listened": {
        D: ["I told her three times where it hurt and she just didn't listen.",
            "I got brushed off. He was typing the whole time I was talking.",
            "He talked over me and then asked my husband how I felt. I was sitting right there.",
            "They said it was all in my head. It took another year before anyone ran a test.",
            "You describe a symptom and it's dismissed before you finish the sentence."],
        H: ["They hold these comment sessions and then nobody listens to what people say.",
            "Our town asked about the water and got brushed off with a leaflet.",
            "They talk at you. I wrote in twice and was not listened to either time.",
            "Any question gets dismissed as if you were a troublemaker."],
        M: ["A machine doesn't listen. It hears the words and skips the part that matters.",
            "I'd type out what is wrong and it would be dismissed because it doesn't fit a box.",
            "I already feel not listened to, and now there wouldn't even be a face.",
            "I tried a chat helper once. It brushed me off with a link."]},
    "mistake": {
        D: ["They gave me the wrong diagnosis and I took pills for it for eight months.",
            "The first doctor missed it completely. The second one saw it in a minute.",
            "I was given the wrong dose in the hospital. A nurse caught it, thank God.",
            "I got misdiagnosed in my twenties and I have second-guessed everyone since."],
        H: ["They got it wrong about the air after the fire and we had already gone back home.",
            "There was a mistake in the notice they sent out and it took weeks to fix.",
            "They missed the outbreak at the plant. We heard about it from neighbors.",
            "They got it badly wrong once and never said so."],
        M: ["It will make a mistake and there will be nobody to answer for it.",
            "I asked one about a rash and it got it wrong. Confidently, too.",
            "I read that it just made it up when it didn't know.",
            "If a person got it wrong I can go back to them. Who do I go back to here?"]},
    "cost": {
        D: ["The bills. You go in for one thing and get three envelopes.",
            "I can't afford to find out what is wrong, so I wait.",
            "They never tell you what it costs until after.",
            "I was charged for a visit that lasted no time at all."],
        H: ["They tell you to get tested and don't mention what it costs.",
            "It's our taxes, and I can't afford what they recommend anyway.",
            "They say it's free and then you get a bill from the clinic."],
        M: ["I bet they charge the same and keep the difference.",
            "Somebody will send a bill for five seconds of computer time.",
            "It won't lower what I pay out of pocket, I know that much."]},
    "conflict": {
        D: ["Every one of them gives me a different answer.",
            "The specialist contradicted my regular doctor and I was stuck in the middle.",
            "First stop the tablets, then start again. Back and forth."],
        H: ["The advice keeps changing. One week it's fine, the next it isn't.",
            "They changed their minds about it so many times that I stopped following.",
            "They contradict each other, the state and the county."],
        M: ["I asked it the same thing twice and got two different answers.",
            "It contradicts what my doctor told me, so who is right?"]},
    "rushed": {
        D: ["I wait an hour and get ten minutes. I leave with half my questions.",
            "You can feel them watching the clock.",
            "In and out. I don't think he knew my name."],
        H: ["They were in such a hurry to get something out that nobody checked it.",
            "Five minutes at a podium and then no questions."],
        M: ["It's there so they can hurry us through even faster.",
            "They'll use it to get people in and out."]},
    "privacy": {
        D: ["I don't know who sees what I tell them. My boss's plan pays for it.",
            "They passed my records around without asking me."],
        H: ["They want my records and won't say what for.",
            "I don't like the government holding my data."],
        M: ["What happens to my data after? Nobody can tell me.",
            "It would be sold to somebody. It always is."]},
    "money": {
        D: ["He gets paid by the people who make the pills, I looked it up.",
            "It's about profit. They push the test that makes money.",
            "The drug companies buy them lunch. You see the bags."],
        H: ["Half of them go and work for the drug companies after.",
            "Follow the profit. Somebody is making money from every announcement."],
        M: ["It'll be built to make money, not to make me better.",
            "Whoever sponsors it decides what it recommends. It's profit."]},
    "treated": {
        D: ["They hear me and slow down because of my accent, like I'm a child.",
            "I get treated differently because I'm on Medicaid. You can see it on their faces.",
            "They judged me the second I walked in."],
        H: ["They don't come to our side of town. People like me aren't who they picture.",
            "The flyers were never in our language. It's because of who I am."],
        M: ["It learned from other people's charts, not from people like me.",
            "It would judge me by my address. A nurse already judged me for less."]},
    "politics": {
        D: ["Some of them bring politics into the exam room."],
        H: ["It depends on whoever is in office that year.",
            "It's political. They say what they are told to say.",
            "The lobbyists write half of it."],
        M: ["The rules for it get written by lobbyists."]},
    "family": {
        D: ["My mother was sent home twice. She died that week. I don't forget that.",
            "My brother went in walking and came out in a chair.",
            "My dad trusted them completely, and look what it got him."],
        H: ["My father worked at that plant and they told him it was safe.",
            "My sister called the hotline for two days."],
        M: ["My grandmother can't even use a phone. Who helps her with it?",
            "My wife is a nurse and she says double-check everything it writes."]},
}
# Said in words the phrase list does not know, so that a reader or a model has something to find.
HIDDEN = {
    "listened": ["I walked out feeling like a number on a clipboard.",
                 "I might as well have been talking to the wall."],
    "mistake": ["They treated me for the wrong thing the whole time.",
                "It took four doctors to find what the first should have."],
    "money": ["Somebody is always getting rich off it.", "I always ask who is getting a cut."],
}
FILLER = ["I don't know. It's more of a feeling.", "Nothing comes to mind right now.", "It depends on the day, really.",
          "Not much. Most have been fine with me.", "Hard to say. I try not to think about it.",
          "It's not about the cost for me, I have good cover.", "I suppose I'm just careful by nature."]
OPENERS = ["", "", "", "Honestly, ", "Well, ", "I mean, ", "Look, "]
TAILS = ["", "", "", " That stays with you.", " So now I ask more questions.", " I haven't been back since.",
         " That's just how I see it.", " I told my friends about it, too."]
FOLLOW_UPS = ["Can you tell me more about that?", "What happened there?", "Is there anything else behind that?",
              "How did that change what you did next?", "What else comes to mind?"]
NAMING = {
    "privacy": "Some people worry about what happens to their health data. Is that true for you?",
    "rushed": "Did you ever feel rushed, or that there was too little time for you?",
    "cost": "Did cost play a part?",
    "money": "Do you think profit plays a part in it?",
}
AGREE = ["Yes, that too.", "Yeah, I guess so.", "A bit, yes.", "Definitely."]
DENY = ["No, not really.", "Not for me, no.", "Hm, no."]

#            raised before survey   raised after survey   chance of a tick once raised, and when not raised
WEIGHTS = {"listened": (3.4, 3.4, .30, .10), "mistake": (2.4, 2.3, .28, .07), "cost": (3.0, 3.0, .95, .22),
           "conflict": (1.9, 1.9, .93, .20), "rushed": (.7, .7, .45, .12), "privacy": (.45, .5, .35, .10),
           "money": (.75, 3.4, .35, .12), "treated": (0, 0, .35, .06), "politics": (.78, .8, .40, .15),
           "family": (2.1, 2.0, 0, 0)}
AGREES = {"privacy": .62, "rushed": .5, "cost": .5, "money": .3}
EDUCATION = ["High school or less", "Some college", "Degree"]
# Chances of 0, 1, 2, 3 and 4 open follow-ups. The invented interviewer asks people with less schooling fewer.
FOLLOW_MIX = {"High school or less": (30, 34, 22, 10, 4), "Some college": (15, 26, 30, 19, 10),
              "Degree": (7, 18, 32, 26, 17)}


def _interview(rnd, topic, edu, panel, politics, order):
    pool = {k: w[order == "survey_first"] for k, w in WEIGHTS.items()}
    pool["treated"] = 2.9 if panel == "Panel B" else .4
    if politics == "Right":
        pool["politics"] *= 1.5
    if topic == M:
        pool["listened"] *= .8
    turns, raised = [("interviewer", TOPICS[topic])], set()

    def answer():
        if rnd.random() < .2:
            turns.append(("respondent", rnd.choice(FILLER)))
            return
        keys = [k for k in pool if k not in raised]
        k = rnd.choices(keys, [pool[k] for k in keys])[0]
        raised.add(k)
        line = rnd.choice(HIDDEN[k]) if k in HIDDEN and rnd.random() < .12 else rnd.choice(LINES[k][topic])
        opener = rnd.choice(OPENERS)
        if opener and not line.startswith(("I ", "I'", "He ")):
            line = line[0].lower() + line[1:]
        turns.append(("respondent", opener + line + rnd.choice(TAILS)))
    answer()
    follow = rnd.choices(range(5), FOLLOW_MIX[edu])[0]
    script = ["open"] * follow + rnd.choices(
        ["privacy", "rushed", "cost", "money"], (38, 34, 9, 7), k=rnd.choice((0, 1, 1, 2)))
    rnd.shuffle(script)
    asked = set()
    for step in script:
        if step == "open":
            turns.append(("interviewer", rnd.choice(FOLLOW_UPS)))
            answer()
        elif step not in asked and step not in raised:
            asked.add(step)
            turns.append(("interviewer", NAMING[step]))
            yes = rnd.random() < AGREES[step]
            turns.append(("respondent", rnd.choice(AGREE if yes else DENY)))
            if yes:
                raised.add(step)
    ticked = [k for k, (_, _, hit, base) in WEIGHTS.items()
              if k != "family" and rnd.random() < (hit if k in raised else base)]
    return turns, ticked


@lru_cache(maxsize=1)
def study(people: int = 1000, seed: int = 352):
    """Three tables in the form the reader's own files have."""
    rnd = random.Random(seed)
    who, survey, turns = [], [], []
    for n in range(people):
        pid = f"R{n + 1:04d}"
        panel = "Panel A" if n % 2 else "Panel B"
        order = "interview_first" if n // 2 % 2 else "survey_first"
        edu = rnd.choices(EDUCATION, (28, 32, 40))[0]
        age = rnd.choice(["18 to 34", "35 to 54", "55 and over"])
        politics = rnd.choices(["Left", "Centre", "Right"], (35, 32, 33))[0]
        weight = round({"High school or less": 1.35, "Some college": 1.0, "Degree": .76}[edu] * rnd.uniform(.7, 1.3), 2)
        who.append({"respondent": pid, "panel": panel, "order": order, "weight": weight,
                    "education": edu, "age": age, "politics": politics})
        for position, topic in enumerate(rnd.sample(list(TOPICS), 3), 1):
            said, ticked = _interview(rnd, topic, edu, panel, politics, order)
            survey.append({"respondent": pid, "topic": topic, "ticked": "; ".join(ticked)})
            turns += [{"respondent": pid, "topic": topic, "position": position, "turn": t, "speaker": s, "text": x}
                      for t, (s, x) in enumerate(said, 1)]
    return who, survey, turns
