"""Code examples a developer can run as they are."""
import os

from .mockapi import API_KEY


def base_url() -> str:
    return os.environ.get("PUBLIC_URL", "https://drilling-api-support-desk-demo.tanglement.dev").rstrip("/")


def python(path: str, paginate: bool) -> str:
    head = f'''import json
import os
import urllib.request

URL = "{base_url()}{path}"
HEADERS = {{"Authorization": "API-Key " + os.environ.get("DRILL_API_KEY", "{API_KEY}")}}


def get(url):
    request = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)

'''
    if paginate:
        return head + '''
records = []
while True:
    page = get(f"{URL}&skip={len(records)}")
    records += page["records"]
    if not page["records"] or len(records) >= page["total_matching"]:
        break

print("rows:", len(records))
print(records[0])
'''
    return head + '''
records = get(URL)["records"]
print("rows:", len(records))
print(records[0])
'''


def javascript(path: str, paginate: bool) -> str:
    head = f'''const URL_ = "{base_url()}{path}";
const headers = {{ Authorization: "API-Key " + (process.env.DRILL_API_KEY || "{API_KEY}") }};

async function get(url) {{
  const response = await fetch(url, {{ headers }});
  if (!response.ok) throw new Error(response.status + " " + (await response.text()));
  return response.json();
}}

(async () => {{
'''
    if paginate:
        body = '''  const records = [];
  let page;
  do {
    page = await get(URL_ + "&skip=" + records.length);
    records.push(...page.records);
  } while (page.records.length && records.length < page.total_matching);
'''
    else:
        body = '''  const { records } = await get(URL_);
'''
    return head + body + '''  console.log("rows:", records.length);
  console.log(records[0]);
})();
'''
