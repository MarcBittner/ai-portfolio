import os
import threading
from contextlib import asynccontextmanager
from pathlib import Path

import torch
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field

from . import audio, corpus, model
from .prepare import prepare

torch.set_num_threads(1)
state: dict = {}
lock = threading.Lock()
MAX_RUNS = 8


@asynccontextmanager
async def lifespan(_: FastAPI):
    path = os.environ.get("CORPUS", "corpus.pt")
    feats = torch.load(path) if os.path.exists(path) else prepare(path)
    data = model.Data(feats["prosody"], feats["mel"])
    state.update(data=data, shards=feats["shards"], baselines=model.baselines(data), runs=[], nets={}, next=1)
    yield
    state.clear()


app = FastAPI(title="Speech reward from listener reactions", lifespan=lifespan)


class RunRequest(BaseModel):
    signals: list[str] = Field(default_factory=lambda: list(corpus.REACTIONS))
    drop_bad_audio: bool = True
    drop_careless: bool = True
    hold_out_scenes: bool = True
    epochs: int = Field(120, ge=10, le=300)
    seed: int = Field(0, ge=0, le=999)


@app.get("/")
def home():
    return FileResponse(Path(__file__).parent / "web" / "index.html")


@app.get("/health")
def health():
    return {"ok": True, "clips": len(state["data"].clips)}


@app.get("/api/overview")
def overview():
    data = state["data"]
    return {"clips": len(data.clips), "events": len(data.events), "listeners": corpus.N_LISTENERS,
            "scenes": corpus.N_SCENES, "held_out": corpus.N_TEST, "shards": state["shards"],
            "panel": len(data.panel), "bad_audio": len(data.bad_audio), "careless": len(data.careless_listeners()),
            "reactions": corpus.REACTIONS, "positive": corpus.POSITIVE, "baselines": state["baselines"],
            "runs": state["runs"]}


@app.get("/api/scenes/{scene}")
def scene(scene: int, run: int | None = None):
    data = state["data"]
    if not 0 <= scene < corpus.N_SCENES:
        raise HTTPException(404, "No such scene.")
    takes = data.clips[scene * corpus.TAKES : (scene + 1) * corpus.TAKES]
    ids = {c["id"] for c in takes}
    rewards = None
    if run is not None:
        if run not in state["nets"]:
            raise HTTPException(404, "That run is gone. Train again.")
        with torch.no_grad():
            rewards = state["nets"][run](data.x[[c["id"] for c in takes]]).squeeze(1).tolist()
    said, reply = corpus.LINES[takes[0]["context"]][(scene // len(corpus.CONTEXTS)) % 2]
    out = []
    for i, clip in enumerate(takes):
        tally = dict.fromkeys(corpus.REACTIONS, 0)
        plays = 0
        for e in data.events:
            for side, key in (("a", "ra"), ("b", "rb")):
                if e[side] in ids and e[side] == clip["id"]:
                    plays += 1
                    for r in e[key]:
                        tally[r] += 1
        values = data.prosody[clip["id"]].tolist()
        out.append({"id": clip["id"], "take": "ABCD"[i], "plays": plays, "reactions": tally,
                    "prosody": {n: round(v, 3) for n, v in zip(audio.PROSODY, values)},
                    "wave": audio.envelope(audio.synth(clip["spec"], clip["seed"])),
                    "bad_audio": clip["id"] in data.bad_audio,
                    "reward": None if rewards is None else round(rewards[i], 2)})
    return {"scene": scene, "context": takes[0]["context"], "said": said, "reply": reply,
            "held_out": scene in corpus.test_scenes(), "takes": out}


@app.get("/api/clips/{clip_id}.wav")
def clip_audio(clip_id: int):
    clips = state["data"].clips
    if not 0 <= clip_id < len(clips):
        raise HTTPException(404, "No such clip.")
    c = clips[clip_id]
    return Response(audio.wav_bytes(audio.synth(c["spec"], c["seed"])), media_type="audio/wav")


@app.post("/api/runs")
def new_run(req: RunRequest):
    unknown = set(req.signals) - set(corpus.REACTIONS)
    if unknown or not req.signals:
        raise HTTPException(422, "Choose at least one known reaction.")
    cfg = model.Config(**{**req.model_dump(), "signals": tuple(req.signals)})
    if not lock.acquire(timeout=60):
        raise HTTPException(429, "Another training run is busy. Try again in a moment.")
    try:
        net, result = model.train(state["data"], cfg)
        result["id"] = state["next"]
        state["next"] += 1
        state["runs"].append(result)
        state["nets"][result["id"]] = net
        while len(state["runs"]) > MAX_RUNS:
            state["nets"].pop(state["runs"].pop(0)["id"])
        return result
    except ValueError as ex:
        raise HTTPException(422, str(ex)) from ex
    finally:
        lock.release()
