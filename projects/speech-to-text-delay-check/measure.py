#!/usr/bin/env python3
"""Fetch the model and the recordings, make the 8-bit copy, time all four ways, write the results.

    pip install -e ".[measure]" && python measure.py

Needs ffmpeg on the path and about 1 GB of disk. Run it with nothing else running.
"""

import argparse
import datetime
import hashlib
import json
import logging
import os
import platform
import random
import subprocess
import sys
import tarfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from sttdelay.decode import greedy  # noqa: E402
from sttdelay.score import count_errors, mark  # noqa: E402
from sttdelay.serve import arrival_offsets, serve_moment  # noqa: E402
from sttdelay.verdict import WAYS  # noqa: E402

REPO = "onnx-community/whisper-tiny.en"
REVISION = "794207fec2761281fe63a23a94b7e9f53a4efbc1"
MODEL_FILES = ["config.json", "generation_config.json", "preprocessor_config.json", "tokenizer_config.json",
               "vocab.json", "merges.txt", "normalizer.json", "special_tokens_map.json", "added_tokens.json",
               "onnx/encoder_model.onnx", "onnx/decoder_model_merged.onnx"]
SPEECH_URL = "https://www.openslr.org/resources/12/test-clean.tar.gz"
SPEECH_MD5 = "32fa31d27d2e1cad72775fee3f4849a9"
PARTS = ["encoder_model", "decoder_model_merged"]
SPEAKERS = [1, 2, 4, 8]
SEED = 2026
SPREAD_S = 0.1
THREADS = 4
WARMUP_MOMENTS = 2


def fetch(url, path):
    if not path.exists():
        print("fetching", url, flush=True)
        path.parent.mkdir(parents=True, exist_ok=True)
        part = path.with_suffix(path.suffix + ".part")
        urllib.request.urlretrieve(url, part)
        part.rename(path)
    return path


def get_model(work):
    for name in MODEL_FILES:
        fetch(f"https://huggingface.co/{REPO}/resolve/{REVISION}/{name}", work / "model" / Path(name).name)
    return work / "model"


def get_speech(work, count):
    """A seeded draw from all of test-clean, leaving out clips longer than the model's 30 s window."""
    import soundfile

    archive = fetch(SPEECH_URL, work / "test-clean.tar.gz")
    if hashlib.md5(archive.read_bytes()).hexdigest() != SPEECH_MD5:
        sys.exit(f"{archive} does not match the published checksum")
    root = work / "LibriSpeech" / "test-clean"
    if not root.exists():
        with tarfile.open(archive) as tar:
            tar.extractall(work, filter="data")
    said = {}
    for trans in root.glob("*/*/*.trans.txt"):
        for line in trans.read_text().splitlines():
            key, text = line.split(" ", 1)
            said[key] = (trans.parent / f"{key}.flac", text)
    keys = sorted(said)
    random.Random(SEED).shuffle(keys)
    clips = []
    for key in keys:
        path, text = said[key]
        if soundfile.info(path).duration <= 30:
            audio, rate = soundfile.read(path, dtype="float32")
            assert rate == 16000
            clips.append({"id": key, "path": path, "said": text, "audio": audio})
        if len(clips) == count:
            break
    return clips, len(said)


def store_shared_tables_once(path):
    """Quantising inside the decoder's two branches leaves each branch its own copy of the same tables."""
    import onnx

    model = onnx.load(path)
    for node in model.graph.node:
        if node.op_type != "If":
            continue
        branches = [a.g for a in node.attribute if a.type == onnx.AttributeProto.GRAPH]
        tables = [{t.name: t for t in g.initializer} for g in branches]
        same = [n for n, t in tables[0].items() if n in tables[1]
                and t.SerializeToString() == tables[1][n].SerializeToString() and len(t.raw_data) > 10_000]
        for name in same:
            model.graph.initializer.append(tables[0][name])
            for g in branches:
                g.initializer.remove(next(t for t in g.initializer if t.name == name))
    onnx.save(model, path)


def make_small(model_dir, work):
    """ONNX Runtime's dynamic quantisation, with its default settings, after its pre-processing step."""
    from onnxruntime.quantization import quant_pre_process, quantize_dynamic

    out = work / "small"
    out.mkdir(exist_ok=True)
    for part in PARTS:
        prepared, small = out / f"{part}.prepared.onnx", out / f"{part}.onnx"
        # The symbolic shape step fails on the merged decoder's two branches.
        quant_pre_process(model_dir / f"{part}.onnx", prepared, skip_symbolic_shape=True)
        options = {"EnableSubgraph": True} if part.startswith("decoder") else {}
        quantize_dynamic(prepared, small, extra_options=options)
        store_shared_tables_once(small)
        prepared.unlink()
    return out


class Model:
    def __init__(self, onnx_dir, model_dir, threads):
        import onnxruntime as ort
        from transformers import WhisperFeatureExtractor, WhisperTokenizer

        options = ort.SessionOptions()
        options.intra_op_num_threads = threads
        options.inter_op_num_threads = 1
        self.encoder, self.decoder = (
            ort.InferenceSession(onnx_dir / f"{part}.onnx", options, providers=["CPUExecutionProvider"])
            for part in PARTS)
        self.features = WhisperFeatureExtractor.from_pretrained(model_dir)
        self.tokenizer = WhisperTokenizer.from_pretrained(model_dir)
        config = json.loads((model_dir / "config.json").read_text())
        generation = json.loads((model_dir / "generation_config.json").read_text())
        heads = config["decoder_attention_heads"]
        self.settings = {
            "start": [config["decoder_start_token_id"], generation["no_timestamps_token_id"]],
            "end": config["eos_token_id"],
            "suppress": generation["suppress_tokens"],
            "begin_suppress": generation["begin_suppress_tokens"],
            "layers": config["decoder_layers"],
            "heads": heads,
            "head_size": config["d_model"] // heads,
        }
        self.size = sum((onnx_dir / f"{part}.onnx").stat().st_size for part in PARTS)

    def transcribe(self, clips):
        features = self.features([c["audio"] for c in clips], sampling_rate=16000, return_tensors="np")
        ids = greedy(self.encoder, self.decoder, features["input_features"].astype("float32"), **self.settings)
        return [self.tokenizer.decode(i, skip_special_tokens=True).strip() for i in ids]


def measure(models, clips, rounds):
    times = {w: {str(n): [] for n in SPEAKERS} for w in WAYS}
    heard = {w: {} for w in WAYS}
    changed = 0
    order_taken = []
    for r in range(rounds):
        for n in SPEAKERS:
            order = WAYS[r % 4:] + WAYS[:r % 4]
            order_taken.append({"round": r + 1, "speakers": n, "ways": order})
            moments = [list(range(i, i + n)) for i in range(0, len(clips), n)]
            for way in order:
                copy, mode = way.split("-")
                model, batched = models[copy], mode == "batch"
                delays, texts, started = [None] * len(clips), [None] * len(clips), time.monotonic()
                for number, moment in enumerate(moments[:WARMUP_MOMENTS] + moments):
                    warm = number < WARMUP_MOMENTS
                    # The same made-up arrivals for all four ways, so they are compared like for like.
                    offsets = arrival_offsets(n, SEED * 1000 + moment[0] + n, SPREAD_S)
                    out, took = serve_moment([clips[i] for i in moment], offsets, model.transcribe, batched,
                                             time.monotonic, time.sleep)
                    if not warm:
                        for i, text, delay in zip(moment, out, took, strict=True):
                            texts[i], delays[i] = text, round(delay * 1000, 1)
                times[way][str(n)].append(delays)
                if r == 0:
                    heard[way][str(n)] = texts
                else:
                    changed += sum(a != b for a, b in zip(texts, heard[way][str(n)], strict=True))
                print(f"round {r + 1} speakers {n} {way}: median {sorted(delays)[len(delays) // 2]} ms "
                      f"({time.monotonic() - started:.0f} s)", flush=True)
    return times, heard, order_taken, changed


def cpu_name():
    for line in Path("/proc/cpuinfo").read_text().splitlines() if Path("/proc/cpuinfo").exists() else []:
        if line.startswith("model name"):
            return line.split(":", 1)[1].strip()
    return platform.processor()


def has_int8_instructions():
    info = Path("/proc/cpuinfo")
    return info.exists() and any(f in info.read_text().split() for f in ("avx512_vnni", "avx_vnni", "asimddp"))


def write_audio(clip, path):
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(clip["path"]), "-ac", "1",
                    "-b:a", "32k", "-map_metadata", "-1", str(path)], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--work", type=Path, default=Path.home() / ".cache" / "speech-delay-check")
    parser.add_argument("--sentences", type=int, default=200, help="a multiple of 8")
    parser.add_argument("--rounds", type=int, default=4, help="4 puts each way in each place once")
    parser.add_argument("--threads", type=int, default=THREADS)
    parser.add_argument("--out", type=Path, default=ROOT / "results" / "measurements.json")
    parser.add_argument("--audio", type=Path, default=ROOT / "web" / "audio")
    args = parser.parse_args()
    logging.disable(logging.WARNING)

    import onnx
    import onnxruntime
    import transformers
    from transformers.models.whisper.english_normalizer import EnglishTextNormalizer

    model_dir = get_model(args.work)
    clips, pool = get_speech(args.work, args.sentences)
    models = {"full": Model(model_dir, model_dir, args.threads),
              "small": Model(make_small(model_dir, args.work), model_dir, args.threads)}
    started = datetime.datetime.now(datetime.timezone.utc)
    times, heard, order_taken, changed = measure(models, clips, args.rounds)

    tidy = EnglishTextNormalizer(json.loads((model_dir / "normalizer.json").read_text()))
    said = [tidy(c["said"]) for c in clips]
    tidied = {w: {n: [tidy(t) for t in heard[w][n]] for n in heard[w]} for w in WAYS}
    errors = {w: {n: count_errors(said, tidied[w][n])[0] for n in tidied[w]} for w in WAYS}

    listen = []
    args.audio.mkdir(parents=True, exist_ok=True)
    for i, clip in enumerate(clips[:10]):
        write_audio(clip, args.audio / f"{i + 1}.mp3")
        listen.append({"id": clip["id"], "file": f"{i + 1}.mp3", "seconds": round(len(clip["audio"]) / 16000, 1),
                       "said": said[i],
                       "heard": {w: {n: mark(said[i], tidied[w][n][i]) for n in tidied[w]} for w in WAYS}})

    result = {
        "measured_at": started.strftime("%Y-%m-%d %H:%M UTC"),
        "minutes": round((datetime.datetime.now(datetime.timezone.utc) - started).total_seconds() / 60),
        "machine": {"processor": cpu_name(), "cores": os.cpu_count(), "threads": args.threads,
                    "int8_instructions": has_int8_instructions(),
                    "system": f"{platform.system()} {platform.machine()}"},
        "versions": {"python": platform.python_version(), "onnxruntime": onnxruntime.__version__,
                     "onnx": onnx.__version__, "transformers": transformers.__version__},
        "model": {"name": "Whisper tiny.en", "export": REPO, "revision": REVISION, "licence": "Apache-2.0"},
        "sizes_mb": {k: round(m.size / 1e6, 1) for k, m in models.items()},
        "speech": {"set": "LibriSpeech test-clean", "licence": "CC BY 4.0", "pool": pool, "seed": SEED,
                   "sentences": len(clips), "ids": [c["id"] for c in clips],
                   "mean_seconds": round(sum(len(c["audio"]) for c in clips) / 16000 / len(clips), 1)},
        "spread_ms": int(SPREAD_S * 1000), "rounds": args.rounds, "warmup_moments": WARMUP_MOMENTS,
        "order": order_taken, "texts_changed_between_rounds": changed,
        "ref_words": sum(len(s.split()) for s in said),
        "errors": errors, "times_ms": times, "said": said, "heard": tidied, "listen": listen,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, separators=(",", ":")))
    print("wrote", args.out)


if __name__ == "__main__":
    main()
