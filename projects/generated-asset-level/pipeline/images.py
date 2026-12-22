import json, os, sys, time, torch
from diffusers import StableDiffusionPipeline, DPMSolverMultistepScheduler

PROP = "{}, single object, full view, centered, game asset, stylized hand painted, isometric three quarter view, plain white background"
NEG = "text, watermark, frame, multiple objects, cropped, ground shadow, scenery, blurry"
TEX = "seamless top down texture of {}, flat even lighting, stylized hand painted game texture, no perspective"
ASSETS = {
  "ground": ("texture", TEX.format("old mossy temple flagstones"), [11, 12, 13, 14]),
  "wall": ("texture", TEX.format("weathered sandstone brick wall"), [21, 22, 23, 24]),
  "relic": ("prop", PROP.format("small golden idol statue relic"), [31, 32, 33, 34]),
  "guardian": ("prop", PROP.format("squat stone golem creature with glowing blue eyes"), [41, 42, 43, 44]),
  "pillar": ("prop", PROP.format("broken ancient stone column"), [51, 52, 53, 54]),
  "urn": ("prop", PROP.format("large clay urn pot"), [61, 62, 63, 64]),
  "explorer": ("prop", PROP.format("chibi explorer character with hat and backpack, standing"), [71, 72, 73, 74]),
}
p = StableDiffusionPipeline.from_pretrained("Lykon/dreamshaper-8", torch_dtype=torch.float16, variant="fp16", safety_checker=None)
p.scheduler = DPMSolverMultistepScheduler.from_config(p.scheduler.config, use_karras_sigmas=True, algorithm_type="dpmsolver++", final_sigmas_type="sigma_min")
p.to("cuda"); p.set_progress_bar_config(disable=True)
convs = [m for net in (p.unet, p.vae) for m in net.modules() if isinstance(m, torch.nn.Conv2d)]
log = []
def run(name, kind, prompt, seed, tag, wrap):
    for m in convs:
        m.padding_mode = "circular" if wrap else "zeros"
    t = time.time()
    im = p(prompt, negative_prompt=NEG, num_inference_steps=28, guidance_scale=7.0,
           generator=torch.Generator("cuda").manual_seed(seed)).images[0]
    f = f"out/{name}_{tag}.png"; im.save(f)
    log.append(dict(asset=name, kind=kind, prompt=prompt, negative=NEG, seed=seed, file=f, wrap=wrap, seconds=round(time.time() - t, 2)))
for name, (kind, prompt, seeds) in ASSETS.items():
    for s in seeds:
        run(name, kind, prompt, s, str(s), kind == "texture")
    if kind == "texture":
        run(name, kind, prompt, seeds[0], f"{seeds[0]}_nowrap", False)
json.dump(log, open("out/images.json", "w"), indent=1)
