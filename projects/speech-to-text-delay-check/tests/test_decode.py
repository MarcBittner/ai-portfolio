import numpy as np

from sttdelay.decode import greedy

END, PAD = 9, 9
LAYERS = 1


class Encoder:
    def run(self, _, feeds):
        return [feeds["input_features"][:, :1, :4].copy()]


class Decoder:
    """Stands in for the model: sentence k says the tokens in script[k], then the end token."""

    def __init__(self, script):
        self.script, self.seen = script, []

    def get_outputs(self):
        class Out:
            def __init__(self, name):
                self.name = name
        names = ["logits"] + [f"present.{i}.{a}.{b}" for i in range(LAYERS) for a in ("decoder", "encoder")
                              for b in ("key", "value")]
        return [Out(n) for n in names]

    def run(self, _, feeds):
        cached = bool(feeds["use_cache_branch"][0])
        past = feeds["past_key_values.0.decoder.key"].shape[2]
        n, width = feeds["input_ids"].shape
        self.seen.append((cached, past, width, feeds["past_key_values.0.encoder.key"].shape[2]))
        step = past + width - 2  # two start tokens
        logits = np.zeros((n, width, 10), np.float32)
        for k in range(n):
            logits[k, -1, self.script[k][step] if step < len(self.script[k]) else END] = 5
            logits[k, -1, 7] = 9  # a suppressed token, which must never be chosen
        grown = np.zeros((n, 1, past + width, 2), np.float32)
        cross = np.zeros((0 if cached else n, 1, 0 if cached else 3, 2), np.float32)
        return [logits, grown, grown, cross, cross]


def run(script, **kw):
    decoder = Decoder(script)
    out = greedy(Encoder(), decoder, np.zeros((len(script), 2, 8), np.float32), start=[1, 2], end=END,
                 suppress=[7], begin_suppress=[], layers=LAYERS, heads=1, head_size=2, **kw)
    return out, decoder


def test_each_sentence_stops_at_its_own_end():
    out, _ = run([[3, 4, 5], [6]])
    assert out == [[3, 4, 5], [6]]


def test_the_cache_is_used_and_the_cross_attention_of_the_first_step_is_kept():
    _, decoder = run([[3, 4, 5]])
    assert decoder.seen[0] == (False, 0, 2, 0)
    assert decoder.seen[1] == (True, 2, 1, 3)
    assert decoder.seen[2] == (True, 3, 1, 3)


def test_a_model_that_never_ends_is_cut_off():
    out, _ = run([[3] * 50], max_tokens=5)
    assert out == [[3] * 5]
