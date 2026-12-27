from pathlib import Path

from ..desk import FILES

SAMPLE = {key: (Path(__file__).parent / name).read_text() for key, name in FILES.items()}
