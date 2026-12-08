# struct-ft Development Plan

## v0.1.0 (this release)
- [x] Schemas and business-rule validation for three document kinds
- [x] Validate / targeted-repair loop with round counting
- [x] Router: Ollama, Anthropic, OpenRouter free slugs, offline extractor
- [x] Dataset builder with dedup and leakage check
- [x] Eval harness and recorded offline results (LoRA row marked not measured)
- [x] FastAPI app, UI with guided strip, tests, live smoke

## Next
- [ ] Train a LoRA on a GPU box and record a measured before/after row
- [ ] Repair-style training examples (faulty output plus errors to corrected JSON)
- [ ] Constrained decoding comparison (grammar-guided vs repair loop)
