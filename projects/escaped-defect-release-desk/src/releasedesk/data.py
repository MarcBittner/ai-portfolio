"""Invented suite, release candidates and member signals for a personal digital protection product."""

COMPONENTS = {
    "breach-alerts": ("Breach alert service", "backend", 5),
    "broker-removal": ("Data broker removal", "backend", 4),
    "sign-in": ("Sign in and MFA", "backend", 5),
    "ios-app": ("iOS app", "mobile", 4),
    "android-app": ("Android app", "mobile", 4),
    "desktop-agent": ("Desktop protection agent", "desktop", 5),
    "member-web": ("Member web portal", "web", 3),
}

# id, component, title, minutes, critical member path, flaky, tags
TESTS = [
    ("BA-01", "breach-alerts", "A new credential exposure creates one alert", 3, True, False, "alert exposure"),
    ("BA-02", "breach-alerts", "Duplicate breach records do not alert twice", 2, False, False, "duplicate"),
    ("BA-03", "breach-alerts", "Alert email is queued within five minutes", 4, True, False, "email alert"),
    ("BR-01", "broker-removal", "Removal request is filed for a matched listing", 5, True, False, "removal request"),
    ("BR-02", "broker-removal", "A relisted profile reopens the case", 6, False, False, "relisted"),
    ("BR-03", "broker-removal", "Broker form timeout is retried", 4, False, True, "timeout retry"),
    ("SI-01", "sign-in", "Sign in with an authenticator code", 2, True, False, "mfa code sign"),
    ("SI-02", "sign-in", "Locked account needs a verified reset", 3, True, False, "reset locked"),
    ("SI-03", "sign-in", "Session ends after password change", 2, False, False, "session password"),
    ("IO-01", "ios-app", "Exposure alert opens from a push notification", 6, True, False, "push alert notification"),
    ("IO-02", "ios-app", "Biometric unlock falls back to passcode", 4, False, False, "biometric unlock"),
    ("IO-03", "ios-app", "Dashboard loads on a slow network", 5, False, True, "slow network"),
    ("AN-01", "android-app", "Sign in and view the exposure list", 6, True, False, "sign exposure list"),
    ("AN-02", "android-app", "App resumes after background eviction", 5, False, False, "background resume"),
    ("AN-03", "android-app", "Call screening permission prompt", 4, False, True, "call permission"),
    ("DA-01", "desktop-agent", "Agent reports protected after install", 8, True, False, "install protected"),
    ("DA-02", "desktop-agent", "Malicious domain is blocked", 6, True, False, "domain block"),
    ("DA-03", "desktop-agent", "Agent updates itself and restarts", 9, False, False, "update restart"),
    ("WE-01", "member-web", "Member sees open removal cases", 3, False, False, "removal cases"),
    ("WE-02", "member-web", "Family member can be invited", 4, False, False, "family invite"),
    ("WE-03", "member-web", "Report download matches the dashboard", 3, False, False, "report download"),
]

RELEASES = {
    "2026.12.3": {
        "title": "Android 15 notification channels and alert batching",
        "changes": [("android-app", "push/NotificationChannels.kt", 212), ("breach-alerts", "alerts/batcher.py", 96), ("member-web", "cases/list.tsx", 18)],
        "fixes": [],
    },
    "2026.12.4": {
        "title": "Desktop agent auto-update rewrite",
        "changes": [("desktop-agent", "updater/service.go", 540), ("sign-in", "tokens/device.py", 34)],
        "fixes": ["desktop-agent"],
    },
    "2027.01.0": {
        "title": "Data broker matching tune-up",
        "changes": [("broker-removal", "match/score.py", 148), ("member-web", "cases/detail.tsx", 61)],
        "fixes": [],
    },
}

# escaped defects found by members, regressions, releases rolled back, hours to triage
HISTORY = [("2026.10.1", 7, 3, 1, 19), ("2026.10.3", 6, 2, 0, 16), ("2026.11.0", 8, 4, 1, 21), ("2026.11.2", 5, 2, 0, 11), ("2026.12.0", 4, 1, 0, 8), ("2026.12.2", 3, 1, 0, 6)]

NOW_HOUR = 30

# id, source, platform component, hour received, hand label used only to score grouping, text
SIGNALS = [
    ("T-101", "ticket", "android-app", 4, "android-push", "No push notification for a new exposure alert on my Pixel after Android 15 update. I only saw it in email. jordan.avery@example.com"),
    ("T-102", "ticket", "android-app", 9, "android-push", "Exposure alert push notification never arrives since the Android 15 update, please call 415-555-0148"),
    ("T-103", "ticket", "android-app", 22, "android-push", "Android 15 phone: push notification for exposure alert missing, email alert did arrive"),
    ("C-201", "crash", "android-app", 11, "android-push", "SecurityException posting notification: channel missing on Android 15 for exposure alert push"),
    ("T-104", "ticket", "desktop-agent", 2, "agent-update", "Desktop agent shows Not Protected after the auto update until I restart the laptop"),
    ("T-105", "ticket", "desktop-agent", 3, "agent-update", "After last night's update the agent says Not Protected. Restart fixes it. +1 212 555 0199"),
    ("C-202", "crash", "desktop-agent", 5, "agent-update", "Agent service failed to restart after update: protected status stale, Not Protected shown"),
    ("T-106", "ticket", "broker-removal", 6, "relisted", "My home address is listed again on a people search site you already removed it from"),
    ("T-107", "ticket", "broker-removal", 14, "relisted", "Address listed again on the people search site after it was removed, case still says closed"),
    ("T-108", "ticket", "broker-removal", 26, "relisted", "Removed listing came back with my address, the case stays closed. sam.ortiz@example.com"),
    ("T-109", "ticket", "sign-in", 12, "mfa-code", "Authenticator code rejected at sign in since I changed phones"),
    ("T-110", "ticket", "sign-in", 17, "mfa-code", "Sign in keeps rejecting the authenticator code on my new phone"),
    ("T-111", "ticket", "member-web", 20, "report", "Downloaded report shows fewer exposures than the dashboard"),
    ("T-112", "ticket", "member-web", 25, "report", "The report download does not match the dashboard count of exposures"),
    ("T-113", "ticket", "ios-app", 28, "ios-face", "Face unlock loops and never offers my passcode"),
    ("T-114", "ticket", "android-app", 27, "android-push", "My phone stayed silent about a leaked password; I only found out by opening the app"),
]
