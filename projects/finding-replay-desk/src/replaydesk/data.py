"""Invented scanner exports and access log for one pull request."""

PULL_REQUEST = {"number": 418, "title": "Add attendee search, record view and badge printing", "author": "dev-a", "files": 4}

SONARQUBE = [
    {"rule": "python:S3649", "severity": "BLOCKER", "component": "registration/search.py", "message": "SQL query built from user input", "key": "sqli"},
    {"rule": "python:S5131", "severity": "MAJOR", "component": "registration/badge.py", "message": "Unescaped user input in HTML", "key": "xss"},
    {"rule": "python:S4790", "severity": "CRITICAL", "component": "registration/cache.py", "message": "Weak hash algorithm (MD5)", "key": "md5"},
]
TENABLE = [
    {"plugin": "WAS-SQLI", "risk": "Critical", "asset": "registration", "url": "/api/attendees/search?q=", "name": "SQL Injection", "key": "sqli"},
    {"plugin": "WAS-TRAVERSAL", "risk": "High", "asset": "registration", "url": "/api/badges/template?name=", "name": "Path Traversal", "key": "traversal"},
    {"plugin": "WAS-XSS", "risk": "Medium", "asset": "registration", "url": "/api/badges/preview?name=", "name": "Cross-Site Scripting", "key": "xss"},
]
BUG_BOUNTY = [
    {"id": "BB-77", "priority": "P2", "title": "I can read another event's registrant by changing the id", "url": "/api/attendees/201", "key": "idor"},
]
DEPENDENCIES = [
    {"package": "example-pdf-render", "installed": "2.1.0", "fixed_in": "2.1.4", "severity": "High",
     "advisory": "Invented advisory: remote file read when render_from_url() is called", "vulnerable_call": "render_from_url", "key": "dep"},
]
# What the service actually calls in that package, as a dependency-usage search would report it.
DEPENDENCY_CALLS = ["render_from_string"]

ACCESS_LOG = [
    "09:02:11 203.0.113.9 GET /api/attendees/search?q=ana 200 1",
    "09:14:40 198.51.100.23 GET /api/attendees/search?q=%27+OR+1%3D1+-- 200 3",
    "09:14:55 198.51.100.23 GET /api/badges/template?name=..%2Fapp%2Fsettings.env 200 1",
    "10:31:02 203.0.113.40 GET /api/attendees/101 200 1",
    "10:31:09 203.0.113.40 GET /api/attendees/201 200 1",
    "11:05:47 203.0.113.9 GET /api/badges/preview?name=Ben 200 1",
    "11:48:13 203.0.113.9 GET /api/badges/template?name=speaker.svg 200 1",
]
