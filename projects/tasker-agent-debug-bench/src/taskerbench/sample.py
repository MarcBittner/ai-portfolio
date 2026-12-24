import json
from pathlib import Path

import yaml

SAMPLE = json.loads(json.dumps(yaml.safe_load(Path(__file__).with_name("sample.yaml").read_text()), default=str))
