"""The edits a visitor may make to the Beanstalk files. Nothing else can be changed."""

import re

from .beanstalk import ENV

BANNER = {"loan-docs": "Lending__Banner", "payoff-quote": "Payoff__Banner", "rate-import": "Rates__Banner"}


def _add_property(text, name, value):
    if f"\n  {ENV}:\n" not in text:
        text += f"  {ENV}:\n"
    # In every sample the environment namespace is either last or absent.
    return text + f"    {name}: {value}\n"


def _bad_indent(text):
    lines = text.splitlines()
    for i in range(1, len(lines)):
        here, above = lines[i], lines[i - 1]
        depth = len(here) - len(here.lstrip())
        same = depth == len(above) - len(above.lstrip())
        if depth and same and re.search(r":\s+\S", above) and ":" in here:
            lines[i] = " " + here
            return "\n".join(lines) + "\n"
    raise ValueError("no line to indent")


def apply(service, files, change):
    files = dict(files)
    saved = "saved-config.cfg.yml"
    if change == "upload-50":
        name = ".platform/nginx/conf.d/elasticbeanstalk/uploads.conf"
        files[name] = files[name].replace("20M", "50M")
    elif change == "health-redirect":
        files[saved] = files[saved].replace("HealthCheckPath: /health/ready", "HealthCheckPath: /account")
    elif change == "new-property":
        files[saved] = _add_property(files[saved], BANNER[service], "Closing-week hours")
    elif change == "min-instances":
        files[saved] = re.sub(r"MinSize: '(\d+)'", lambda m: f"MinSize: '{4 if m[1] == '2' else 2}'",
                              files[saved])
    elif change == "bad-indent":
        name = next(n for n in sorted(files) if n.startswith(".ebextensions/"))
        files[name] = _bad_indent(files[name])
    return files
