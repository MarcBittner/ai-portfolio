# Claims behind the README

- "A rejected model answer is not used." | src/gate/engine.py (run: chosen becomes "model" only after check passes) | live POST /api/run use_model=true with a wrong model answer returned chosen=deterministic
