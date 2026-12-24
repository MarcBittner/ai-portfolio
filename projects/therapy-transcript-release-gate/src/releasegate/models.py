"""The model versions under test: scikit-learn classifiers fitted at startup, one per label."""

from dataclasses import dataclass

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.preprocessing import FunctionTransformer

from .data import DIMENSIONS, Case

CLINICIANS = ("Therapist", "Coordinator")
PEOPLE = ("Client", "Participant")


def whole(turns) -> str:
    return " ".join(t for _, t in turns)


def said_by(turns, names) -> str:
    return " ".join(t for who, t in turns if who in names)


def _person(rows):
    return [said_by(t, PEOPLE) for t in rows]


def _clinician(rows):
    return [said_by(t, CLINICIANS) for t in rows]


def _whole(rows):
    return [whole(t) for t in rows]


def _branch(select, **tfidf):
    return Pipeline([("select", FunctionTransformer(select)), ("tfidf", TfidfVectorizer(**tfidf))])


def bag_of_words():
    return _branch(_whole)


def speaker_aware():
    return FeatureUnion(
        [
            ("person", _branch(_person, ngram_range=(1, 2))),
            ("clinician", _branch(_clinician, ngram_range=(1, 2))),
        ]
    )


class RoleRepair:
    """Decides who is speaking from the words of a turn, so a wrong diarization label does no harm."""

    def __init__(self, cases: list[Case]):
        clean = [turn for c in cases if c.diarization == "clean labels" for turn in c.turns]
        self.clf = Pipeline(
            [("tfidf", TfidfVectorizer(ngram_range=(1, 2))), ("clf", LogisticRegression(max_iter=1000))]
        ).fit([said for _, said in clean], [_role(who) for who, _ in clean])

    def __call__(self, rows):
        flat = [said for turns in rows for _, said in turns]
        roles = iter(self.clf.predict(flat).tolist())
        names = {"clinician": CLINICIANS[0], "person": PEOPLE[0], "other": "Family member"}
        return [tuple((names[next(roles)], said) for _, said in turns) for turns in rows]


def _role(who: str) -> str:
    return "clinician" if who in CLINICIANS else "person" if who in PEOPLE else "other"


@dataclass(frozen=True)
class Spec:
    id: str
    name: str
    note: str
    features: object
    repair: bool = False
    second_round: bool = False
    leak: bool = False


SPECS = {
    s.id: s
    for s in (
        Spec("v1", "v1 bag of words (in production)", "Every word in one bag; speakers ignored.",
             bag_of_words),
        Spec("v2", "v2 speaker-aware", "Separate features for the client's turns and the clinician's.",
             speaker_aware),
        Spec("v3", "v3 label repair plus a second labelling round",
             "Works out who is speaking from the words, and adds 800 newly labelled transcripts.",
             speaker_aware, repair=True, second_round=True),
        Spec("v4", "v4 the one with the great score",
             "Bag of words, but its training file picked up benchmark transcripts.",
             bag_of_words, leak=True),
    )
}
PRODUCTION = "v1"


class Model:
    def __init__(self, spec: Spec, splits: dict[str, list[Case]]):
        self.spec = spec
        cases = list(splits["train"])
        if spec.second_round:
            cases += splits["round2"]
        if spec.leak:
            cases += splits["bench"][::2]
        self.training_turns = [c.turns for c in cases]
        self.prepare = RoleRepair(cases) if spec.repair else list
        rows = self.prepare(self.training_turns)
        self.pipes = {}
        for dim in DIMENSIONS:
            clf = LogisticRegression(max_iter=1000, class_weight="balanced")
            pipe = Pipeline([("features", spec.features()), ("clf", clf)])
            self.pipes[dim] = pipe.fit(rows, [c.gold(dim) for c in cases])

    def probabilities(self, rows) -> dict[str, list[float]]:
        ready = self.prepare(rows)
        return {d: p.predict_proba(ready)[:, 1].tolist() for d, p in self.pipes.items()}
