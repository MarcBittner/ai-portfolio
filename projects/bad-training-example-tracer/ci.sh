# The page needs no training library. The tests of the training do, so they get a second run with them.
ci_python
python3 -m venv "$scratch/t"
# shellcheck disable=SC1091
. "$scratch/t/bin/activate"
pip install -q --disable-pip-version-check --extra-index-url https://download.pytorch.org/whl/cpu \
  -r requirements-train.txt -e ".[dev]"
pytest -q -rs
deactivate
