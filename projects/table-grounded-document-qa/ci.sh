# CPU-only torch: the default Linux wheel pulls several GB of CUDA libraries.
python3 -m venv "$scratch/v"
. "$scratch/v/bin/activate"
pip install -q --disable-pip-version-check torch --index-url https://download.pytorch.org/whl/cpu
pip install -q --disable-pip-version-check -e ".[dev]"
ruff check src tests
pytest -q
deactivate
