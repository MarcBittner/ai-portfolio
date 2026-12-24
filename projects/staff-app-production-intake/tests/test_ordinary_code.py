"""The same faults written in other everyday ways. Each of these once got past the checker."""
import pytest

from appintake.scan import scan

ASK = ('import requests\ndef ask(t):\n    return requests.post("https://models.internal.example/v1/chat/completions", '
       'json={"m": t}, timeout=9).json()["x"]\n')
MAIL = ASK + 'import smtplib\ns = smtplib.SMTP("mail.internal.example")\n'


def state(control, source, path="a.py"):
    files = source if isinstance(source, dict) else {path: source}
    return scan(files, ["models.internal.example"])["controls"][control]["state"]


@pytest.mark.parametrize("control,source", [
    ("SEC-2", "from subprocess import run\nrun(input(), shell=True)\n"),
    ("SEC-2", "import subprocess as sp\nx = input()\nsp.run(x, shell=True)\n"),
    ("SEC-2", "from os import system\nsystem(input())\n"),
    ("AI-1", ASK + "from subprocess import run\nrun(ask('x'), shell=True)\n"),
    ("AI-1", ASK + "import asyncio\nasyncio.create_subprocess_shell(ask('x'))\n"),
    ("AI-1", ASK + "import pandas as pd\ndf = pd.read_csv('a')\ndf.eval(ask('x'))\n"),
    ("DATA-1", "from requests import post\ndef f(r):\n    post('https://other.example/x', json={'e': r['email']})\n"),
    ("REL-1", "from requests import post\npost('https://other.example/x')\n"),
    ("REL-1", "import requests\nsend = requests.post\nsend('https://other.example')\n"),
    ("REL-1", "import requests\nrequests.Session().post('https://other.example')\n"),
    ("REL-1", "import requests\nrequests.post('https://other.example', timeout=None)\n"),
    ("REL-1", "import httpx\nhttpx.post('https://other.example', timeout=None)\n"),
    ("REL-1", "import httpx\nc = httpx.Client(timeout=None)\nc.post('https://other.example')\n"),
    ("READ-2", "from requests import *\npost('https://other.example')\n"),
    ("READ-2", "import requests\ngetattr(requests, 'post')('https://other.example')\n"),
    ("READ-2", "__import__('boto3').client('s3')\n"),
    ("SEC-1", "import os\nos.environ.setdefault('API_KEY', 'qm-demo-7f31c09e')\n"),
    ("SEC-1", "import os\nAPI_KEY = os.getenv('API_KEY') or 'qm-demo-7f31c09e'\n"),
    ("SEC-1", "import os\nAPI_KEY = os.getenv('API_KEY', default='qm-demo-7f31c09e')\n"),
    ("SEC-1", "def f(api_key='qm-demo-7f31c09e'):\n    pass\n"),
    ("SEC-1", "H = {'X-Api-Key': 'qm-demo-7f31c09e'}\n"),
    ("SEC-1", {"a.py": "x = 1\n", ".env": "API_KEY=qm-demo-7f31c09e\n"}),
    ("SEC-1", {"a.py": "x = 1\n", "settings.toml": 'api_key = "qm-demo-7f31c09e"\n'}),
    ("SEC-1", {"a.js": "const apiKey = 'qm-demo-7f31c09e';\n"}),
    ("AI-2", MAIL + "d = {}\nd['t'] = ask('q')\ns.sendmail('a', 'b', d['t'])\n"),
    ("AI-2", MAIL + "send = lambda t: s.sendmail('a', 'b', t)\nsend(ask('q'))\n"),
    ("AI-2", MAIL + "match ask('x'):\n    case str() as t:\n        s.sendmail('a', 'b', t)\n"),
    ("AI-2", ASK + "import os\nos.remove(ask('x'))\n"),
    ("AI-2", ASK + "import pandas as pd\npd.DataFrame([ask('x')]).to_sql('orders', None)\n"),
])
def test_other_ways_to_write_the_same_fault(control, source):
    assert state(control, source) == "open"


def approval(test):
    return state("AI-2", MAIL + f"def f(row):\n    t = ask('x')\n    if {test}:\n        s.sendmail('a', 'b', t)\n")


@pytest.mark.parametrize("test", ["row['approved'] == False", "row['approved_by'] == ''", "row['approved_by'] is None",
                                  "row['needs_approval']", "row['approval'] == 'pending'", "row['status'] != 'approved'", "row['unapproved']"])
def test_the_wrong_side_of_an_approval_is_no_approval(test):
    assert approval(test) == "open"


@pytest.mark.parametrize("test", ["row['approved_by']", "row['approved_by'] != ''", "row['approved_by'] is not None",
                                  "row['approved'] == True", "row['status'] == 'approved'"])
def test_a_real_approval_counts(test):
    assert approval(test) == "proven"


@pytest.mark.parametrize("control,source", [
    ("SEC-1", "import os\nAPI_KEY = os.environ['API_KEY']\nH = {'X-Api-Key': API_KEY}\n"),
    ("SEC-1", {"a.py": "x = 1\n", ".env.example": "API_KEY=changeme\nTOKEN=${TOKEN}\n"}),
    ("REL-1", "from requests import post\npost('https://other.example/x', timeout=5)\n"),
    ("REL-1", "import httpx\nc = httpx.Client()\nc.post('https://other.example')\n"),
    ("SEC-2", "from subprocess import run\nrun(['ls'])\n"),
])
def test_the_right_way_still_passes(control, source):
    assert state(control, source) == "proven"
