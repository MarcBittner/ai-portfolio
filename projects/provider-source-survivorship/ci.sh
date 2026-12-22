# ci-tools: java
ci_default
python3 -m venv "$scratch/lint"
"$scratch/lint/bin/pip" install -q --disable-pip-version-check -e .
"$scratch/lint/bin/python" -m provider_survivorship.standards ddl
