"""Synthetic researcher reports against a fictional streaming data platform, with hand-typed labels."""

REPORTS = [
    {"id": "VR-101", "day": 1, "researcher": "nightowl", "title": "Broker crashes and leaks memory on an oversized record batch header",
     "text": "The C++ broker trusts the record count in the produce request header. An unauthenticated client can send a batch that claims more records than the buffer holds and the wire protocol parser reads past it, a heap buffer overflow. "
             "Steps to reproduce: start a single broker on version 24.2, send the attached 61 byte frame, AddressSanitizer reports heap-buffer-overflow in decode_batch.",
     "label": {"class": "memory-overflow", "component": "broker", "severity": "Critical", "status": "triaged"}},
    {"id": "VR-102", "day": 2, "researcher": "k.ferris", "title": "Use-after-free when a partition moves during fetch",
     "text": "A race between partition rebalance and an in-flight fetch leaves the C++ broker holding a freed segment reader, a use-after-free. An authenticated consumer can crash the broker by timing fetches during a move. "
             "Steps to reproduce: three brokers on version 24.2, loop partition moves while consuming, crash within a minute.",
     "label": {"class": "use-after-free", "component": "broker", "severity": "Medium", "status": "triaged"}},
    {"id": "VR-103", "day": 3, "researcher": "ada_r", "title": "Read-only user can create admin API keys in the cloud control plane",
     "text": "The Go control plane checks that the caller is signed in but not their role on POST /v1/apikeys. A read-only user can mint a key with the admin role, a missing authorization check. "
             "Steps to reproduce: sign in as a viewer, send the request with role=admin, use the returned key to delete a topic.",
     "label": {"class": "authz", "component": "control-plane", "severity": "High", "status": "triaged"}},
    {"id": "VR-104", "day": 4, "researcher": "mpatel", "title": "Console shows another tenant's topic messages by changing the cluster id",
     "text": "In the web console the message viewer takes the cluster id from the URL. Changing the id returns messages belonging to another tenant. "
             "Steps to reproduce: open the viewer, replace the cluster id with one from a second account, messages load.",
     "label": {"class": "tenant-isolation", "component": "console", "severity": "High", "status": "triaged"}},
    {"id": "VR-105", "day": 5, "researcher": "zero.cool", "title": "Data transform can escape the WebAssembly sandbox and read host files",
     "text": "A transform built with the Rust SDK can pass a crafted pointer to a host function that is not bounds checked, a sandbox escape that reads files on the host, including other tenants' data. "
             "Steps to reproduce: deploy the attached transform as any user with deploy rights, it prints /etc/hostname.",
     "label": {"class": "sandbox-escape", "component": "transforms", "severity": "Critical", "status": "triaged"}},
    {"id": "VR-106", "day": 6, "researcher": "helpful_dev", "title": "SASL password written to control plane debug log",
     "text": "When connector setup fails, the Go control plane logs the full config including the SASL password in clear text. Anyone with log access on the host (local) with admin rights can read it. "
             "Steps to reproduce: create a connector with a wrong broker address, grep the log.",
     "label": {"class": "secret-in-logs", "component": "control-plane", "severity": "Medium", "status": "triaged"}},
    {"id": "VR-107", "day": 8, "researcher": "second_finder", "title": "Heap overflow in produce request parsing",
     "text": "Sending a produce request with a wrong record count makes the broker read out of bounds, a heap buffer overflow in the parser. No credentials needed. "
             "Steps to reproduce: send the frame to port 9092, the broker segfaults.",
     "label": {"class": "memory-overflow", "component": "broker", "severity": "Critical", "status": "duplicate"}},
    {"id": "VR-108", "day": 9, "researcher": "scanbot", "title": "Your site is vulnerable, please pay bounty",
     "text": "My scanner says your console has many critical issues. Please send payment and I will share details.",
     "label": {"class": "unclassified", "component": "console", "severity": "None", "status": "needs-info"}},
]
