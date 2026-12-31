rm -rf "$scratch/v"
python3 -m venv "$scratch/v"
. "$scratch/v/bin/activate"
pip install -q --disable-pip-version-check -r requirements-dev.txt ruff==0.8.4
ruff check app tests
pytest -q
deactivate
