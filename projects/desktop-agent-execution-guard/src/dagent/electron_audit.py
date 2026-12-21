"""Static review of an Electron app's security configuration (main process, preload, package)."""
from __future__ import annotations

import re

SAMPLE = """\
// main.js
const win = new BrowserWindow({
  webPreferences: {
    nodeIntegration: true,
    contextIsolation: false,
    sandbox: false,
    webSecurity: false,
    preload: path.join(__dirname, 'preload.js'),
  },
});
win.loadURL('http://updates.example.internal/app/index.html');
app.on('web-contents-created', (_e, wc) => { wc.setWindowOpenHandler(() => ({ action: 'allow' })); });
autoUpdater.setFeedURL({ url: 'http://updates.example.internal/feed' });
// preload.js
contextBridge.exposeInMainWorld('api', { ipc: ipcRenderer });
shell.openExternal(userSuppliedUrl);
"""

RULES: list[dict] = [
    {"id": "EL-01", "sev": "critical", "title": "Node integration enabled in a renderer",
     "pattern": r"nodeIntegration\s*:\s*true",
     "why": "Any script that runs in the page (XSS, a malicious tool output rendered as HTML) gets the full Node API: file system, child processes.",
     "fix": "nodeIntegration: false; expose a narrow API through a preload script."},
    {"id": "EL-02", "sev": "critical", "title": "Context isolation disabled",
     "pattern": r"contextIsolation\s*:\s*false",
     "why": "Page scripts share a JavaScript world with the preload, so they can reach privileged objects by prototype tampering.",
     "fix": "contextIsolation: true (the default) and contextBridge for every exposed function."},
    {"id": "EL-03", "sev": "high", "title": "Renderer sandbox disabled",
     "pattern": r"sandbox\s*:\s*false",
     "why": "The renderer runs without the Chromium OS-level sandbox, so a renderer bug is a full-user compromise.",
     "fix": "sandbox: true; move privileged work to the main process behind validated IPC."},
    {"id": "EL-04", "sev": "high", "title": "Web security disabled",
     "pattern": r"webSecurity\s*:\s*false|allowRunningInsecureContent\s*:\s*true",
     "why": "Same-origin policy and mixed-content blocking are off.",
     "fix": "Remove the flag; use a custom protocol or CORS-correct endpoints."},
    {"id": "EL-05", "sev": "high", "title": "Remote or plain-HTTP content loaded into a window",
     "pattern": r"loadURL\(\s*['\"]http://",
     "why": "Unauthenticated content on the wire is code in a privileged window.",
     "fix": "Ship the UI inside the package and load it from a custom protocol or file."},
    {"id": "EL-06", "sev": "high", "title": "Whole IPC object exposed to the page",
     "pattern": r"exposeInMainWorld\([^)]*ipcRenderer\b",
     "why": "The page can send any channel, including ones the main process trusts.",
     "fix": "Expose one function per allowed channel and validate arguments in the main process."},
    {"id": "EL-07", "sev": "high", "title": "Auto-update feed over HTTP",
     "pattern": r"setFeedURL\([^)]*http://",
     "why": "An on-path attacker can serve a malicious update unless every update is signature-checked.",
     "fix": "HTTPS feed, code-signed installers, verify the signature and pin the publisher before applying."},
    {"id": "EL-08", "sev": "medium", "title": "openExternal on an unvalidated URL",
     "pattern": r"openExternal\(\s*(?!['\"]https://)[A-Za-z_]",
     "why": "A crafted link can launch a local protocol handler or file.",
     "fix": "Parse the URL and allow only https: to an allowlist of hosts."},
    {"id": "EL-09", "sev": "medium", "title": "New windows allowed without a policy",
     "pattern": r"setWindowOpenHandler\([^)]*action\s*:\s*['\"]allow['\"]",
     "why": "Child windows inherit trust and can navigate anywhere.",
     "fix": "Deny by default; open allowlisted URLs in the system browser."},
    {"id": "EL-10", "sev": "medium", "title": "No Content-Security-Policy",
     "pattern": None,
     "why": "Without a CSP, one injected script tag runs.",
     "fix": "Set a strict CSP header or meta tag: default-src 'self'; script-src 'self'."},
]

ORDER = {"critical": 0, "high": 1, "medium": 2}


def audit(text: str) -> dict:
    findings = []
    lines = text.splitlines()
    for r in RULES:
        if r["pattern"] is None:
            if not re.search(r"Content-Security-Policy|content_security_policy", text, re.I):
                findings.append({**{k: r[k] for k in ("id", "sev", "title", "why", "fix")}, "line": None, "evidence": "no CSP found"})
            continue
        rx = re.compile(r["pattern"])
        for n, line in enumerate(lines, 1):
            if rx.search(line):
                findings.append({**{k: r[k] for k in ("id", "sev", "title", "why", "fix")}, "line": n, "evidence": line.strip()})
    findings.sort(key=lambda f: (ORDER[f["sev"]], f["id"]))
    counts = {s: sum(1 for f in findings if f["sev"] == s) for s in ORDER}
    verdict = "BLOCK RELEASE" if counts["critical"] else "FIX BEFORE RELEASE" if counts["high"] else "SHIP WITH TRACKED ITEMS" if findings else "PASS"
    return {"verdict": verdict, "counts": counts, "findings": findings, "rules_checked": len(RULES)}
