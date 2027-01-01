"""Greedy decoding of a Whisper export: one encoder session and one merged decoder session."""

import numpy as np


def greedy(encoder, decoder, features, *, start, end, suppress, begin_suppress, layers, heads, head_size,
           max_tokens=224):
    """features: (sentences, mel bins, frames). Returns the token ids of each sentence."""
    n = features.shape[0]
    hidden = encoder.run(None, {"input_features": features})[0]
    names = [o.name for o in decoder.get_outputs()][1:]
    empty = np.zeros((n, heads, 0, head_size), np.float32)
    past = {name.replace("present", "past_key_values"): empty for name in names}
    ids = np.tile(np.array(start, np.int64), (n, 1))
    out = [[] for _ in range(n)]
    done = [False] * n
    for step in range(max_tokens):
        cached = step > 0
        logits, *present = decoder.run(None, {
            "input_ids": ids,
            "encoder_hidden_states": hidden,
            "use_cache_branch": np.array([cached]),
            **past,
        })
        for name, value in zip(names, present, strict=True):
            # The cached branch returns empty cross-attention: keep what the first step computed.
            if not (cached and ".encoder." in name):
                past[name.replace("present", "past_key_values")] = value
        scores = logits[:, -1, :].copy()
        scores[:, suppress] = -np.inf
        if step == 0 and begin_suppress:
            scores[:, begin_suppress] = -np.inf
        chosen = scores.argmax(axis=1)
        for k, token in enumerate(chosen):
            if not done[k]:
                if token == end:
                    done[k] = True
                else:
                    out[k].append(int(token))
        if all(done):
            break
        ids = np.where(done, end, chosen).astype(np.int64)[:, None]
    return out
