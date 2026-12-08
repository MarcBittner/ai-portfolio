"""Render the device-trust policy as Okta device-assurance Terraform (text only, not applied)."""
from __future__ import annotations

from device_gate.data import MIN_OS


def render() -> str:
    mac = ".".join(map(str, MIN_OS["macOS"]))
    win = ".".join(map(str, MIN_OS["Windows"]))
    return f'''# Generated from device_gate.checks policy. Tier 1 apps (SOX scope) also need EDR, patch age <= 30 days
# and an MDM check-in within 7 days: those signals come from Jamf / Intune and are matched in the
# Okta authentication policy rule, not in device assurance.
resource "okta_policy_device_assurance_macos" "tier1_macos" {{
  name                 = "device-trust-macos"
  os_version           = "{mac}"
  disk_encryption_type = ["ALL_INTERNAL_VOLUMES"]
  secure_hardware_present = false
}}

resource "okta_policy_device_assurance_windows" "tier1_windows" {{
  name                 = "device-trust-windows"
  os_version           = "{win}"
  disk_encryption_type = ["ALL_INTERNAL_VOLUMES"]
  secure_hardware_present = false
}}

resource "okta_app_signon_policy_rule" "tier1_device_trust" {{
  name                        = "tier1-managed-compliant-device"
  policy_id                   = okta_app_signon_policy.tier1.id
  access                      = "ALLOW"
  device_is_managed           = true
  device_assurances_included  = [
    okta_policy_device_assurance_macos.tier1_macos.id,
    okta_policy_device_assurance_windows.tier1_windows.id,
  ]
  re_authentication_frequency = "PT2H"
  priority                    = 1
}}

resource "okta_app_signon_policy_rule" "catch_all_deny" {{
  name      = "deny-everything-else"
  policy_id = okta_app_signon_policy.tier1.id
  access    = "DENY"
  priority  = 99
}}
'''
