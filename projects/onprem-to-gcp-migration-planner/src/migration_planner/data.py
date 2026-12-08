"""Synthetic data center: a fictional freight company with two ESXi clusters."""

from __future__ import annotations

# name, os, role, vcpu, ram_gb, disk_gb, p95 cpu %, p95 ram %, owner note
_VMS = [
    ("web-01", "ubuntu22", "web", 8, 16, 80, 18, 40, "Stateless nginx and the React bundle. Deploys from Jenkins."),
    ("web-02", "ubuntu22", "web", 8, 16, 80, 17, 39, "Same as web-01, behind the F5."),
    ("api-01", "ubuntu20", "api", 16, 64, 120, 31, 55, "Java order API. It connects to the database at 10.20.4.11, the address is in application.properties."),
    ("api-02", "ubuntu20", "api", 16, 64, 120, 29, 52, "Second order API node. Sessions are kept in local memory so the F5 uses sticky sessions."),
    ("orders-db", "ubuntu20", "mysql", 16, 128, 1800, 44, 70, "MySQL 5.7 primary. Reporting runs a UDF we compiled ourselves."),
    ("orders-db-ro", "ubuntu20", "mysql", 8, 64, 1800, 22, 48, "MySQL read replica for dashboards."),
    ("track-api", "debian11", "api", 4, 8, 60, 35, 50, "Python tracking API, already runs in Docker."),
    ("track-db", "debian11", "postgres", 8, 32, 400, 28, 58, "Postgres 14 for tracking events."),
    ("edi-gateway", "rhel7", "app", 4, 16, 200, 12, 33, "Partners whitelist our public IP for EDI. Dana restarts the AS2 service by hand every Monday."),
    ("label-print", "win2012", "app", 4, 8, 100, 9, 41, "Label printing server. The vendor licence is tied to a USB dongle plugged into the host."),
    ("wms-core", "win2019", "app", 8, 32, 500, 26, 61, "Warehouse system. Handheld scanners find it by multicast on the warehouse VLAN."),
    ("file-01", "rhel8", "files", 4, 16, 4000, 8, 30, "NFS share that api-01, api-02 and wms-core all write to."),
    ("batch-01", "ubuntu22", "batch", 8, 32, 200, 21, 35, "Nightly invoice cron, about 40 minutes, no inbound traffic."),
    ("wiki-01", "ubuntu18", "app", 2, 8, 60, 5, 30, "Internal wiki. Nobody remembers who set it up."),
]

KEYS = ("name", "os", "role", "vcpu", "ram_gb", "disk_gb", "cpu_p95", "ram_p95", "note")
VMS = [dict(zip(KEYS, v, strict=True)) for v in _VMS]

# source, destination, port: 30 days of observed connections
FLOWS = [
    ("internet", "web-01", 443),
    ("internet", "web-02", 443),
    ("partners", "edi-gateway", 443),
    ("web-01", "api-01", 8080),
    ("web-02", "api-02", 8080),
    ("web-01", "track-api", 8000),
    ("api-01", "orders-db", 3306),
    ("api-02", "orders-db", 3306),
    ("orders-db-ro", "orders-db", 3306),
    ("batch-01", "orders-db-ro", 3306),
    ("track-api", "track-db", 5432),
    ("api-01", "file-01", 2049),
    ("api-02", "file-01", 2049),
    ("wms-core", "file-01", 2049),
    ("wms-core", "orders-db", 3306),
    ("edi-gateway", "api-01", 8080),
    ("api-01", "label-print", 9100),
]

# legacy ASA-style rules: id, source, destination, port ("any" allowed)
LEGACY_RULES = [
    ("acl-10", "internet", "web-01", 443),
    ("acl-11", "internet", "web-02", 443),
    ("acl-20", "partners", "edi-gateway", 443),
    ("acl-30", "any", "any", "any"),
    ("acl-40", "internet", "wiki-01", 22),
    ("acl-50", "api-01", "orders-db", 3306),
]

LINK_MBPS = 500
