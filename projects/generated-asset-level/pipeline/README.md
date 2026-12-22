Offline scripts that made the art. They need a CUDA GPU and are not run by the site or by CI.

Order: `images.py` (concepts and textures), `mesh.py` (image to 3D, needs a TripoSR checkout in `./triposr`),
`clean.py` (loose parts, triangle budgets, UVs, colour bake, LODs), `textures.py` (seam score, normal and roughness),
`audio.py`, `render_views.py` (the before and after pictures).

`images.py` holds the first prompt round. The later rounds changed only the prompts, negative prompt and seeds, which
are recorded per candidate in `src/asset_level/static/manifest.json`.
