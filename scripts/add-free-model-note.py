#!/usr/bin/env python3
"""Adds the shared 'limited free models' note to every demo UI that calls a model (Marc 12-08). Idempotent."""
import pathlib, re, sys
NOTE = ('<p class="free-model-note" style="max-width:960px;margin:24px auto;padding:0 16px;'
        'font-size:12px;line-height:1.5;opacity:.75;text-align:center">'
        'AI answers in this demo are backed by limited free models: a free hosted tier first, '
        'then a small CPU model on a shared demo server. When they are busy, the page shows its '
        'built-in answer instead.</p>\n')
root = pathlib.Path(__file__).resolve().parent.parent / "projects"
uses = re.compile(r"chat/completions|LLM_GATEWAY_URL")
done = skipped = 0
for proj in sorted(p for p in root.iterdir() if p.is_dir()):
    py = [f for f in proj.rglob("*.py") if "tests" not in f.parts]
    if not any(uses.search(f.read_text(errors="ignore")) for f in py):
        continue
    pages = [p for p in proj.glob("src/*/static/index.html")]
    if not pages:
        print("NO-STATIC", proj.name); skipped += 1; continue
    for page in pages:
        s = page.read_text()
        if "free-model-note" in s:
            continue
        i = s.lower().rfind("</body>")
        page.write_text(s[:i] + NOTE + s[i:] if i >= 0 else s.rstrip("\n") + "\n" + NOTE); done += 1
print(f"added {done}, skipped {skipped}", file=sys.stderr)
