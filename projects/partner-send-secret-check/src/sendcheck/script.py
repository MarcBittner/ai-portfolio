"""The PowerShell text that would put the chosen rule into a tenant. This demo never runs it."""

from .check import NAMED, TAGS

POLICY = f'''# For the third setting. Run in Security & Compliance PowerShell, in your own tenant.
# This demo runs none of it. Compare results with Test-DataClassification before you rely on them.

# 1. Upload the rule package (download it from the same page).
New-DlpSensitiveInformationTypeRulePackage -FileData ([System.IO.File]::ReadAllBytes("$PWD\\process-secrets.xml"))

# 2. A policy in simulation mode: it records what it would stop and enforces nothing.
New-DlpCompliancePolicy -Name "Process secrets (simulation)" -Mode TestWithoutNotifications `
  -ExchangeLocation All -SharePointLocation All -OneDriveLocation All

# 3. Content shared with people outside: block them and notify the file's owner.
New-DlpComplianceRule -Name "Process secrets to people outside" -Policy "Process secrets (simulation)" `
  -ContentContainsSensitiveInformation @(
    @{{Name="{NAMED}"; minCount="1"}},
    @{{Name="{TAGS}"; minCount="1"}}) `
  -AccessScope NotInOrganization -BlockAccess $true -BlockAccessScope PerUser -NotifyUser Owner

# 4. Compare one passage before use:
# Test-DataClassification -TextToClassify "Velorite was fired at 772 °C with a holding time of 13 h."
'''
