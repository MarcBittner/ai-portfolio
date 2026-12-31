# The code is in app/, not src/.
python3 -m venv "$scratch/v"
. "$scratch/v/bin/activate"
pip install -q --disable-pip-version-check -e ".[dev]"
ruff check app tests
pytest -q
deactivate
