"""The voice check on the sample recordings, compared with what was really spoken into them."""
import struct
import tracemalloc

import numpy as np
import pytest

from swapgate import gate, samples, voice, wav


def assessed(sid, settled=None, flip=()):
    s = samples.BY_ID[sid]
    turns = [dict(t, speaker=gate.OTHER[t["speaker"]]) if i in flip else t for i, t in enumerate(s["turns"], 1)]
    s = dict(s, turns=turns)
    return s, gate.assess(s, samples.heard(sid)["voices"], settled)


@pytest.mark.parametrize("sid,problems", [
    ("S-201", []), ("S-202", ["swap"]), ("S-203", ["reversed"]), ("S-204", ["close"]), ("S-205", ["third"]),
    ("S-206", []), ("S-207", ["joined"]), ("S-208", ["swap"]), ("S-209", []), ("S-210", [])])
def test_each_sample_shows_the_fault_that_was_built_into_it(sid, problems):
    assert assessed(sid)[1]["problems"] == problems


def test_the_swapped_turns_are_exactly_the_wrong_ones():
    for sid, settled in (("S-202", None), ("S-208", None), ("S-203", "A")):
        s, found = assessed(sid, settled)
        for t, f in zip(s["turns"], found["turns"], strict=True):
            assert (f["finding"] == "swapped") == (t["truth"] != t["speaker"]), (sid, t["text"])


def test_the_moment_two_people_meet_in_one_turn_is_found_within_a_tenth_of_a_second():
    s, found = assessed("S-207")
    t, w = next((t, w) for t, w in zip(s["turns"], found["voices"]["turns"], strict=True) if t["truth"] == "both")
    assert abs(w["split"] - t["truth_join"]) < .1
    first, second = [r["text"] for r in gate.rework(s, found, "repair", {})[0] if r["turn"] == s["turns"].index(t)]
    assert first == "What was the first sign that it was starting?" and second.startswith("My chest")


def test_planted_swaps_are_found_or_asked_about_and_never_waved_through():
    """Every stretch of 2 turns or more, up to half a session, in the seven sessions with two clear voices."""
    tried = missed = false = 0
    for sid in ("S-201", "S-202", "S-205", "S-206", "S-207", "S-209", "S-210"):
        n = len(samples.BY_ID[sid]["turns"])
        for size in range(2, n // 2 + 1):
            for first in range(1, n - size + 2):
                s, found = assessed(sid, flip=range(first, first + size))
                tried += 1
                for t, f in zip(s["turns"], found["turns"], strict=True):
                    if t["truth"] in gate.ROLES:
                        missed += f["finding"] == "agrees" and t["speaker"] != t["truth"]
                        false += f["finding"] == "swapped" and t["speaker"] == t["truth"]
    print(tried, missed, false)
    assert tried == 367
    assert (missed, false) == (0, 0)


def test_the_words_name_the_clinician_only_when_the_labels_are_split_about_evenly():
    half = assessed("S-206", flip=range(1, 7))[1]
    assert half["labels_say"] is None and half["words_say"] == half["clinician_voice"] and half["problems"] == ["swap"]
    whole = assessed("S-206", flip=range(1, 13))[1]
    assert whole["clinician_voice"] is None and whole["problems"] == ["reversed"]


def test_a_lone_wrong_turn_slips_through_only_when_it_is_too_short_and_is_then_marked():
    slipped, tried = [], 0
    for sid, s in samples.BY_ID.items():
        for n in range(1, len(s["turns"]) + 1):
            f = assessed(sid, flip=(n,))[1]["turns"][n - 1]
            t = samples.BY_ID[sid]["turns"][n - 1]
            wrong = t["truth"] in gate.ROLES and gate.OTHER[t["speaker"]] != t["truth"]
            tried += wrong
            if wrong and f["finding"] == "agrees":
                slipped.append((sid, n))
                assert f["taken"]
    assert tried == 97
    assert slipped == [("S-202", 18), ("S-207", 11), ("S-208", 12), ("S-210", 12)]


def test_one_voice_alone_never_reaches_the_bar_and_two_clear_voices_do():
    alone, pairs = [], []
    for s in samples.SESSIONS:
        features, voiced = voice.frames(samples.recording(s["id"]))
        for who in gate.ROLES:
            mine = [(t["start"], t["end"]) for t in s["turns"] if t["truth"] == who]
            alone.append(voice.compare(features, voiced, mine)["separation"])
        pairs.append(samples.heard(s["id"])["voices"]["separation"])
    assert round(max(alone), 1) == 4.1
    assert max(alone) < gate.MIN_SEPARATION
    assert sorted(pairs)[0] < gate.MIN_SEPARATION < sorted(pairs)[1]


def test_wav_codings_agree_and_length_survives():
    t = np.arange(16000) / 8000
    tone = .4 * np.sin(2 * np.pi * 200 * t)
    assert np.abs(wav.read(wav.pcm16(tone)) - tone).max() < 1e-3
    back = wav.read(wav.encode_adpcm(tone))[:16000]
    assert np.sqrt(np.mean((back - tone) ** 2)) < .01


def test_a_stereo_44_khz_file_is_brought_to_8_khz_mono():
    t = np.arange(88200) / 44100
    both = np.column_stack([np.sin(2 * np.pi * 220 * t), np.sin(2 * np.pi * 220 * t)]) * .5
    body = (both * 32767).astype("<i2").tobytes()
    data = wav._riff(struct.pack("<HHIIHH", 1, 2, 44100, 176400, 4, 16), body)
    wave = wav.read(data)
    assert abs(len(wave) - 16000) <= 1
    assert abs(np.median(2 ** voice.frames(wave)[0][:, 0]) - 220) < 8


@pytest.mark.parametrize("data", [b"", b"RIFF", b"ID3 not a wav at all", b"RIFF\0\0\0\0WAVEfmt \x10\0\0\0" + bytes(16),
                                  wav.pcm16(np.zeros(100))])
def test_broken_sound_is_refused_in_words(data):
    with pytest.raises(wav.BadAudio):
        wav.read(data)


def test_silence_is_not_an_error():
    assert samples.listen(np.zeros(80000), [dict(start=i, end=i + 1) for i in range(8)])["separation"] == 0


@pytest.mark.parametrize("bits,rate", [(8, 44100), (8, 19600), (4, 48000)])
def test_the_largest_upload_stays_small_in_memory(bits, rate):
    size = 5_800_000
    body = np.random.default_rng(1).integers(100, 156, size, dtype=np.uint8).tobytes()
    if bits == 4:
        data = wav._riff(struct.pack("<HHIIHHHH", 17, 1, rate, rate // 2, 1024, 4, 2, 2041), body)
    else:
        data = wav._riff(struct.pack("<HHIIHH", 1, 1, rate, rate, 1, 8), body)
    tracemalloc.start()
    voice.frames(wav.read(data))
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    assert peak < 90_000_000
