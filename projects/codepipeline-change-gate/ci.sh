# ci-tools: python
ci_default
python3 -m venv "$scratch/v"
"$scratch/v/bin/pip" install -q cfn-lint
"$scratch/v/bin/cfn-lint" build/templates/*.yaml
