import importlib
import re
from pathlib import Path

from allergy_pipeline import aws

TEMPLATE = (Path(__file__).parents[1] / "template.yaml").read_text()


def test_template_handlers_exist():
    handlers = re.findall(r"Handler: (\S+)", TEMPLATE)
    assert len(handlers) == 2
    for dotted in handlers:
        module, name = dotted.rsplit(".", 1)
        assert callable(getattr(importlib.import_module(module), name))


def test_template_names_match_the_code():
    for name in (aws.BUCKET, aws.TABLE, aws.QUEUE, aws.DLQ):
        assert re.search(rf"Name: {name}\b", TEMPLATE), name
    assert f"maxReceiveCount: {aws.MAX_RECEIVES}" in TEMPLATE
