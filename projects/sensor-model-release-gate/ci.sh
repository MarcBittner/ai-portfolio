# ci-tools: dotnet python
python3 -m venv "$scratch/v"
"$scratch/v/bin/pip" install -q --disable-pip-version-check -r ml/requirements.txt
"$scratch/v/bin/python" -W ignore ml/train.py --out artifacts
ci_dotnet
