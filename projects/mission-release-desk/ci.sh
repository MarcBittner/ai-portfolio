# ci-tools: python
python3 -m venv "$scratch/v"
. "$scratch/v/bin/activate"
pip install -q --disable-pip-version-check fastapi==0.115.6 uvicorn==0.34.0 httpx==0.28.1 pytest==8.3.4
python3 -m pytest -q
deactivate
