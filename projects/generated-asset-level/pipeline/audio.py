import json, sys, time, numpy as np, torch, soundfile as sf
from diffusers import AudioLDMPipeline

SOUNDS = dict(
    pickup=("a bright magical chime, single coin collect sound, video game", 2.5),
    hit=("a heavy stone impact thud with rumble", 2.5),
    win=("a short triumphant fanfare with bells", 4.0),
    ambient=("quiet wind through ancient stone ruins with distant birds", 8.0),
)
log = []
p = AudioLDMPipeline.from_pretrained("cvssp/audioldm-s-full-v2", torch_dtype=torch.float16).to("cuda")
p.set_progress_bar_config(disable=True)
for name, (prompt, secs) in SOUNDS.items():
    for seed in [1, 2, 3, 4]:
        t = time.time()
        a = p(prompt, negative_prompt="low quality, noise, speech", num_inference_steps=60, audio_length_in_s=secs,
              generator=torch.Generator("cuda").manual_seed(seed)).audios[0]
        f = f"out/{name}_{seed}.wav"; sf.write(f, a, 16000)
        x = np.abs(a); peak = float(x.max())
        lead = float(np.argmax(x > 0.1 * peak) / 16000)
        rms = float(np.sqrt((a ** 2).mean()))
        spec = np.abs(np.fft.rfft(a)); freq = np.fft.rfftfreq(len(a), 1 / 16000)
        log.append(dict(asset=name, prompt=prompt, seed=seed, file=f, seconds=round(time.time() - t, 2), peak=round(peak, 2),
                        lead_silence_s=round(lead, 2), rms=round(rms, 3), centroid_hz=int((spec * freq).sum() / spec.sum())))
        print(log[-1])
json.dump(log, open("out/audio.json", "w"), indent=1)
