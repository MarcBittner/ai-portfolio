# The shared step lints src/; this project's code is in app/ and scripts/.
python3 -m venv "$scratch/v"
. "$scratch/v/bin/activate"
pip install -q --disable-pip-version-check -e ".[dev]"
ruff check app tests scripts
pytest -q
deactivate
