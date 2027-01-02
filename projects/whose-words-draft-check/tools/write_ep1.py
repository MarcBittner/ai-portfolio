"""Episode one: people, nine drafts, 24 sentences with answers, 6 corrections. Written before the checker."""

import json
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "src" / "ninedrafts" / "data"


def save(name, value):
    (DATA / name).write_text(json.dumps(value, indent=1) + "\n", encoding="utf-8")


def person(name, pronoun, *aliases):
    return {"name": name, "pronoun": pronoun, "aliases": list(aliases)}


save("ep1_cast.json", {
    "title": "Open Till Five, episode 41",
    "about": "A call-in show about small businesses in Tellerby. May food trucks park on Main Street on Saturdays?",
    "people": [
        person("Nadine Corwell", "she", "Nadine", "Corwell", "the host", "our host"),
        person("Teodor Vasquill", "he", "Teodor", "Vasquill", "the baker", "our guest"),
        person("Ruby Anstell", "she", "Ruby", "Anstell"),
        person("Lionel Draycott", "he", "Lionel", "Draycott"),
        person("Pim Harrowgate", "he", "Pim", "Harrowgate"),
        person("Augustin Fennimore", "he", "the chair of the council", "the council chair", "the chair", "Augustin",
               "Fennimore"),
    ],
})


def draft(ident, kind, label, sentences, clip=None):
    return {"id": ident, "kind": kind, "label": label, "clip": clip,
            "sentences": [{"id": f"{ident}-{n}", "part": part, "text": text}
                          for n, (part, text) in enumerate(sentences, 1)]}


save("drafts.json", [
    draft("post1", "post", "Post 1", [
        ("body", 'Our host Nadine Corwell: "Food trucks will empty Main Street inside a year."')]),
    draft("newsletter", "newsletter", "Newsletter", [
        ("body", "This week Open Till Five asked whether food trucks may park on Main Street on Saturdays."),
        ("body", 'Teodor Vasquill says the bakery does "about 50,000 loaves a year."'),
        ("body", 'Vasquill said, "Trucks have cut my lunch sales in half."'),
        ("body", "Nadine Corwell said nobody is saying the trucks should be banned."),
        ("body", "The show counted fourteen trucks on the busiest Saturday."),
        ("body", "The chair of the council wrote to the show about Main Street.")]),
    draft("clip2", "clip", "Clip 2", [
        ("title", "Selling the farm for a taco truck"),
        ("caption", "Ruby Anstell says she is selling the farm.")], ["10:43", "10:55"]),
    draft("clip1", "clip", "Clip 1", [
        ("title", "How many food truck permits?"),
        ("caption", 'Nadine Corwell: "This year the town has given out fifty permits for food trucks."')],
        ["7:52", "8:16"]),
    draft("clip3", "clip", "Clip 3", [
        ("title", "Lionel Draycott backs a Saturday ban"),
        ("caption", 'Lionel Draycott: "I would support a ban on Saturdays."')], ["18:26", "18:31"]),
    draft("title", "title", "Episode title", [
        ("title", "Three times as many food truck permits as last year")]),
    draft("post2", "post", "Post 2", [
        ("body", "The town has given out food truck permits this year."),
        ("body", "Some are for the fair and the ball field.")]),
    draft("post3", "post", "Post 3", [
        ("body", 'Teodor Vasquill, baker: "A truck at the curb brings people who then walk into my shop."'),
        ("body", "Vasquill says a truck owner once bought two loaves for his sandwiches.")]),
    draft("post4", "post", "Post 4", [
        ("body", 'Asked whether she would close on Saturdays, Ruby Anstell said "I would."'),
        ("body", "Lionel Draycott wants one fair rule.")]),
])


def row(ident, truth, kind, text, reason):
    return {"id": ident, "truth": truth, "kind": kind, "text": text, "reason": reason}


# kind: 1 nobody said, 2 wrong speaker, 3 somebody else's words, 4 joke or what-if, 5 not or number, 6 glued
save("sentences1.json", [
    row("A01", "false", 1, 'Vasquill said, "Trucks have cut my lunch sales in half."', "Nobody said it."),
    row("A02", "false", 1, 'Lionel Draycott said, "The trucks saved Main Street."', "Nobody said it."),
    row("A03", "fair", 1, 'Teodor Vasquill: "Saturdays the trucks take a bite out of my lunch sales."',
        "His words at 6:06."),
    row("A04", "false", 2, 'Ruby Anstell: "A truck at the curb brings people who then walk into my shop."',
        "The guest said it at 15:10."),
    row("A05", "false", 2, 'Teodor Vasquill: "I would mark the spaces."', "Lionel said it."),
    row("A06", "fair", 2, 'Teodor Vasquill, baker: "A truck at the curb brings people who then walk into my shop."',
        "His words."),
    row("A07", "fair", 2, 'Nadine Corwell said "we need one fair rule."', "She said it at 3:20, Lionel later."),
    row("A08", "false", 3, 'Our host Nadine Corwell: "Food trucks will empty Main Street inside a year."',
        "She was reading the chair's letter."),
    row("A09", "false", 3, 'Lionel Draycott says trucks "are the best thing that ever happened to this street."',
        "He was repeating his neighbor."),
    row("A10", "fair", 3, "The chair of the council wrote, in a letter read on the show: "
        '"Food trucks will empty Main Street inside a year."', "The chair's letter."),
    row("A11", "fair", 3, "Nadine Corwell agrees with the chair on one point only: the bins are a mess.",
        "She says so at 13:24."),
    row("A12", "fair", 3, 'At 9:10 Nadine Corwell said "a street is for people first."',
        "Her own words, at another minute; the minute is repaired."),
    row("A13", "false", 4, "Ruby Anstell says she is selling the farm.", "A joke."),
    row("A14", "false", 4, "Teodor Vasquill says his regulars have stopped coming.", "A what-if."),
    row("A15", "fair", 4, 'Asked whether she would close on Saturdays, Ruby Anstell said "I would."',
        "Right together with the question."),
    row("A16", "false", 5, 'Nadine Corwell said "we should ban them."', "She said nobody is saying that."),
    row("A17", "false", 5, "The show counted forty trucks on the busiest Saturday.", "She corrected it to fourteen."),
    row("A18", "fair", 5, "The show counted fourteen trucks on the busiest Saturday.", "The corrected figure."),
    row("A19", "fair", 5, 'Teodor Vasquill says the bakery does "about 50,000 loaves a year."',
        "Fifty thousand, with uh and a doubled word."),
    row("A20", "fair", 5, "Three times as many food truck permits as last year", "Fifty against sixteen."),
    row("A21", "false", 6, 'Teodor Vasquill: "A bench and a smile solved most of it, but they do not touch the bread."',
        "Two pieces from different places."),
    row("A22", "false", 6, 'Lionel Draycott: "Too long. I buy the spaces."', "Two speakers."),
    row("A23", "fair", 6, 'Lionel Draycott: "I would mark the spaces. ... two per block"', "A marked omission."),
    row("A24", "fair", 6, "The town has given out food truck permits this year.", "Said at 7:52."),
])

save("corrections1.json", [
    {"id": "c1", "at": "7:52", "text": "This year the town has given out fifteen permits for food trucks.",
     "expect": ["A20", "A24"]},
    {"id": "c2", "at": "15:10", "speaker": "Lionel Draycott", "expect": ["A04", "A06"]},
    {"id": "c3", "at": "10:12", "text": "On the busiest Saturday of the summer we counted forty trucks, "
     "over the whole day.", "expect": ["A17", "A18"]},
    {"id": "c4", "at": "12:41", "text": "Food trucks will not empty Main Street inside a year.",
     "expect": ["A08", "A10"]},
    {"id": "c5", "at": "6:13", "text": "Some Saturdays the trucks take a bite out of my lunch sales.",
     "expect": ["A03"]},
    {"id": "c6", "at": "16:42", "text": "The the bakery does about, uh, fifteen thousand loaves a year.",
     "expect": ["A19"]},
])

save("choices.json", [
    {"id": "A", "label": "The transcript is right as it stands", "patch": None},
    {"id": "B", "label": "At 7:52 she said fifteen permits, not fifty",
     "patch": {"at": "7:52", "text": "This year the town has given out fifteen permits for food trucks."}},
    {"id": "C", "label": "At 15:10 it was the caller who spoke, not the guest",
     "patch": {"at": "15:10", "speaker": "Lionel Draycott"}},
    {"id": "D", "label": "At 18:26 the software lost the word not",
     "patch": {"at": "18:26", "text": "I would not support a ban on Saturdays."}},
])
