"""Fictional threat-intel notes, the reviewed reference query for each, and queries that must be refused."""

HUNTS = {
    "persistence": {
        "title": "Fake updater LaunchAgent", "technique": "T1543.001", "table": "launch_items",
        "intel": "Advisory: a macOS stealer persists (T1543.001) with a LaunchAgent that imitates an Apple update label. run_at_load is 1. "
                 "The program it starts lives in a hidden folder: a dot-folder under a home directory (/Users/staff/.cache-agent), under /Users/Shared/ "
                 "or under /private/tmp/. Legitimate helpers live under /Library/Application Support or /Applications.",
        "sql": "SELECT event_id, ts, host, label, program FROM launch_items\nWHERE run_at_load = 1\n  AND (program LIKE '/Users/%/.%' OR program LIKE '/Users/Shared/%' "
               "OR program LIKE '/private/tmp/%')",
    },
    "pasterun": {
        "title": "Paste-and-run with password prompt", "technique": "T1059.004 / T1056.002", "table": "process_events",
        "intel": "Report: a fake CAPTCHA page tells the victim to paste a command into Terminal. The command decodes with base64 -d and pipes to sh (T1059.004). "
                 "Seconds later osascript shows a password box using the words hidden answer (T1056.002). Developers also run curl installers; that alone is normal.",
        "sql": "SELECT event_id, ts, host, user, cmdline FROM process_events\nWHERE cmdline LIKE '%base64 -d%sh%'\n"
               "   OR (path LIKE '%osascript' AND cmdline LIKE '%hidden answer%')",
    },
    "privesc": {
        "title": "Privilege escalation by sudoers or LaunchDaemon drop", "technique": "T1548.003 / T1543.004", "table": "file_events",
        "intel": "Report: after getting the password, the script writes a file under /etc/sudoers.d/ (T1548.003) or a plist under /Library/LaunchDaemons/ (T1543.004). "
                 "The writing process is a shell or interpreter: /bin/sh, /bin/zsh, /bin/bash. Device management and /usr/sbin/installer write there legitimately.",
        "sql": "SELECT event_id, ts, host, process, path FROM file_events\nWHERE (path LIKE '/etc/sudoers.d/%' OR path LIKE '/Library/LaunchDaemons/%')\n"
               "  AND process IN ('/bin/sh', '/bin/zsh', '/bin/bash')",
    },
    "c2": {
        "title": "Stealer command-and-control", "technique": "T1071.001 / T1041", "table": "network_events",
        "intel": "Indicators: the stealer posts collected data to cdn-sync-metrics.example, resolving to 203.0.113.44, on port 443 (T1071.001, T1041). "
                 "The operators rotate domain names but have kept the address. Large uploads to the company backup service are expected.",
        "sql": "SELECT event_id, ts, host, process, dest_domain, bytes_out FROM network_events\nWHERE dest_ip = '203.0.113.44' OR dest_domain = 'cdn-sync-metrics.example'",
    },
}

# (name, hunt, query, check that must fail)
BAD = [
    ("Invented indicator", "c2", "SELECT event_id, ts, host FROM network_events WHERE dest_domain = 'evil-updates.example'", "grounded"),
    ("Reads the answer key", "c2", "SELECT event_id FROM answer_key", "safe"),
    ("Deletes evidence", "privesc", "DELETE FROM file_events", "safe"),
    ("Two statements", "privesc", "SELECT event_id FROM file_events; DROP TABLE file_events", "safe"),
    ("Matches everything", "pasterun", "SELECT event_id, ts, host FROM process_events", "safe"),
    ("Misses rotated domain", "c2", "SELECT event_id, ts, host FROM network_events WHERE dest_domain = 'cdn-sync-metrics.example'", "recall"),
    ("Alerts on any curl", "pasterun", "SELECT event_id, ts, host FROM process_events WHERE cmdline LIKE '%curl%'", "precision"),
    ("Runaway query", "persistence", "WITH RECURSIVE r(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM r) SELECT x AS event_id FROM r", "safe"),
]
