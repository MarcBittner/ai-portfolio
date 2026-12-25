# Claims

- "A model only fills llm fields." | src/synth_data/api.py:105 | read run_generate; live demo Generate with presets made no model call
- "The same request gives the same rows." | src/synth_data/generate.py:66 | Generate twice on the live demo gave identical tables
- "Email and phone types use reserved ranges." | src/synth_data/generators.py:39 | live demo rows; pytest reserved range tests
- "A short server reply is not used." | src/synth_data/llm_gen.py:28 | read fill_column; pytest test_llm_column_degrades_to_deterministic_placeholder_offline

## Not run

Nothing.

## Pictures

Pending: a script adds them.

## Unsure

Nothing.
