python3 -m venv "$scratch/v"
. "$scratch/v/bin/activate"
pip install -q --disable-pip-version-check fastapi==0.115.6 uvicorn==0.34.0 pytest httpx ruff
python3 scripts/get_opa.py bin/opa
ruff check app scripts tests
pytest -q
deactivate
