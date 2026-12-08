"""Synthetic tenant. Names are invented; nothing here is real."""
from __future__ import annotations

TODAY = "2026-12-08"

APPS = ["okta", "google", "slack", "zoom", "atlassian", "aws", "gcp"]
SENSITIVE = {"aws", "gcp"}
LICENSED = {"zoom", "atlassian"}

ROLES = {
    "engineer": {"okta": ["eng"], "google": ["eng@"], "slack": ["#eng", "#oncall"], "zoom": ["pro"],
                 "atlassian": ["jira-users", "confluence-users"], "aws": ["dev-readonly"]},
    "security": {"okta": ["sec", "okta-readonly-admin"], "google": ["sec@"], "slack": ["#security", "#oncall"],
                 "zoom": ["pro"], "atlassian": ["jira-users", "confluence-users"],
                 "aws": ["sec-audit"], "gcp": ["sec-audit"]},
    "support": {"okta": ["support"], "google": ["support@"], "slack": ["#support"], "zoom": ["pro"],
                "atlassian": ["jira-users", "jsm-agents"]},
    "finance": {"okta": ["finance"], "google": ["finance@"], "slack": ["#finance"],
                "atlassian": ["confluence-users"]},
    "it": {"okta": ["it", "okta-super-admin"], "google": ["it@", "workspace-admin"],
           "slack": ["#it-help", "#oncall"], "zoom": ["pro", "zoom-admin"],
           "atlassian": ["jira-users", "confluence-users", "jira-admins"], "aws": ["dev-readonly"]},
}

SENSITIVE_GROUPS = {"okta-super-admin", "workspace-admin", "zoom-admin", "jira-admins"}

OWNERS = {"aws": "security", "gcp": "security", "okta": "it", "google": "it",
          "slack": "it", "zoom": "it", "atlassian": "it"}

SHIPPING_DAYS = {"US": 3, "CA": 4, "PT": 5, "DE": 5, "FR": 5, "IT": 6, "ES": 5, "PL": 6, "BR": 12, "AR": 14, "MX": 10}
CUSTOMS = {"BR", "AR", "MX"}

MIN_OS = {"macos": "14.5", "windows": "10.0.22631"}

USERS = [
    {"id": "u1", "name": "lena", "role": "engineer", "manager": "u9", "country": "PT", "status": "active",
     "mfa": "hardware", "last_login_days": 0, "device": "d1",
     "apps": {"okta": ["eng"], "google": ["eng@"], "slack": ["#eng", "#oncall"], "zoom": ["pro"],
              "atlassian": ["jira-users", "confluence-users"], "aws": ["dev-readonly"]}},
    {"id": "u2", "name": "omar", "role": "engineer", "manager": "u9", "country": "BR", "status": "active",
     "mfa": "totp", "last_login_days": 1, "device": "d2",
     "apps": {"okta": ["eng"], "google": ["eng@"], "slack": ["#eng"], "zoom": ["pro"],
              "atlassian": ["jira-users", "confluence-users"], "aws": ["dev-readonly"]}},
    {"id": "u3", "name": "priya", "role": "support", "manager": "u8", "country": "CA", "status": "active",
     "mfa": "totp", "last_login_days": 0, "device": "d3",
     "apps": {"okta": ["support"], "google": ["support@"], "slack": ["#support"], "zoom": ["pro"],
              "atlassian": ["jira-users", "jsm-agents"]}},
    {"id": "u4", "name": "tomas", "role": "engineer", "manager": "u9", "country": "DE", "status": "active",
     "mfa": "hardware", "last_login_days": 0, "device": "d4",
     "apps": {"okta": ["eng", "okta-super-admin"], "google": ["eng@"], "slack": ["#eng", "#oncall"],
              "zoom": ["pro"], "atlassian": ["jira-users", "confluence-users"],
              "aws": ["dev-readonly", "prod-admin"], "gcp": ["prod-admin"]}},
    {"id": "u5", "name": "iris", "role": "finance", "manager": "u8", "country": "US", "status": "active",
     "mfa": "totp", "last_login_days": 2, "device": "d5",
     "apps": {"okta": ["finance"], "google": ["finance@"], "slack": ["#finance"],
              "atlassian": ["confluence-users"]}},
    {"id": "u6", "name": "noor", "role": "engineer", "manager": "u9", "country": "US", "status": "terminated",
     "end_date": "2026-11-20", "mfa": "totp", "last_login_days": 18, "device": "d6",
     "apps": {"slack": ["#eng"], "atlassian": ["jira-users"], "aws": ["dev-readonly"]}},
    {"id": "u7", "name": "jonas", "role": "support", "manager": "u8", "country": "US", "status": "active",
     "mfa": "totp", "last_login_days": 140, "device": None,
     "apps": {"okta": ["support"], "google": ["support@"], "slack": ["#support"], "zoom": ["pro"],
              "atlassian": ["jira-users", "jsm-agents"]}},
    {"id": "u8", "name": "rhea", "role": "it", "manager": None, "country": "US", "status": "active",
     "mfa": "hardware", "last_login_days": 0, "device": "d7",
     "apps": {"okta": ["it", "okta-super-admin"], "google": ["it@", "workspace-admin"],
              "slack": ["#it-help", "#oncall"], "zoom": ["pro", "zoom-admin"],
              "atlassian": ["jira-users", "confluence-users", "jira-admins"], "aws": ["dev-readonly"]}},
    {"id": "u9", "name": "dana", "role": "security", "manager": None, "country": "US", "status": "active",
     "mfa": "hardware", "last_login_days": 0, "device": "d8",
     "apps": {"okta": ["sec", "okta-readonly-admin"], "google": ["sec@"], "slack": ["#security", "#oncall"],
              "zoom": ["pro"], "atlassian": ["jira-users", "confluence-users"],
              "aws": ["sec-audit"], "gcp": ["sec-audit"]}},
]

DEVICES = [
    {"id": "d1", "owner": "u1", "os": "macos", "os_version": "14.6", "encrypted": True, "checkin_days": 0, "enrolled": True},
    {"id": "d2", "owner": "u2", "os": "macos", "os_version": "13.6", "encrypted": True, "checkin_days": 2, "enrolled": True},
    {"id": "d3", "owner": "u3", "os": "windows", "os_version": "10.0.22631", "encrypted": True, "checkin_days": 1, "enrolled": True},
    {"id": "d4", "owner": "u4", "os": "macos", "os_version": "14.7", "encrypted": False, "checkin_days": 3, "enrolled": True},
    {"id": "d5", "owner": "u5", "os": "macos", "os_version": "14.7", "encrypted": True, "checkin_days": 0, "enrolled": True},
    {"id": "d6", "owner": "u6", "os": "macos", "os_version": "14.5", "encrypted": True, "checkin_days": 30, "enrolled": True},
    {"id": "d7", "owner": "u8", "os": "macos", "os_version": "15.1", "encrypted": True, "checkin_days": 0, "enrolled": True},
    {"id": "d8", "owner": "u9", "os": "macos", "os_version": "15.1", "encrypted": True, "checkin_days": 0, "enrolled": True},
    {"id": "d9", "owner": None, "os": "macos", "os_version": "14.7", "encrypted": True, "checkin_days": 60, "enrolled": False},
]

STOCK = {"US": 4, "CA": 1, "PT": 2, "DE": 2, "FR": 0, "BR": 1, "AR": 0}

CONTROLS = {
    "terminated_access": ["SOC 2 CC6.2", "ISO 27001 A.5.18"],
    "weak_mfa": ["SOC 2 CC6.1", "ISO 27001 A.8.5"],
    "entitlement_drift": ["SOC 2 CC6.3", "ISO 27001 A.5.15"],
    "device_posture": ["SOC 2 CC6.7", "ISO 27001 A.8.1"],
    "unreturned_device": ["SOC 2 CC6.5", "ISO 27001 A.5.11"],
    "dormant_licence": ["SOC 2 CC6.2", "ISO 27001 A.5.18"],
    "unmanaged_device": ["SOC 2 CC6.7", "ISO 27001 A.8.1"],
}
