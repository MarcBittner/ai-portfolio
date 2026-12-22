# CPU-only torch: the default Linux wheel pulls several GB of GPU libraries.
venv=$(mktemp -d)/v
python3 -m venv "$venv"
. "$venv/bin/activate"
pip install -q --disable-pip-version-check torch --index-url https://download.pytorch.org/whl/cpu
pip install -q --disable-pip-version-check -e '.[dev]'
ruff check src tests scripts
pytest -q
deactivate
rm -rf "$(dirname "$venv")"
