resource "azuread_conditional_access_policy" "require_compliant_device" {
  display_name = "Require a compliant device for all staff (all)"
  state        = "enabledForReportingButNotEnforced"

  conditions {
    client_app_types = ["browser", "mobileAppsAndDesktopClients"]

    applications {
      included_applications = ["All"]
    }

    users {
      included_groups = [var.group_ids["all-staff"]]
      excluded_groups = [var.group_ids["emergency-access"], var.group_ids["service-accounts"]]
    }
  }

  grant_controls {
    operator          = "OR"
    built_in_controls = ["compliantDevice"]
  }
}

resource "azuread_conditional_access_policy" "block_legacy_auth" {
  display_name = "Block legacy authentication (all)"
  state        = "enabledForReportingButNotEnforced"

  conditions {
    client_app_types = ["exchangeActiveSync", "other"]

    applications {
      included_applications = ["All"]
    }

    users {
      included_groups = [var.group_ids["all-staff"]]
      excluded_groups = [var.group_ids["emergency-access"], var.group_ids["service-accounts"]]
    }
  }

  grant_controls {
    operator          = "OR"
    built_in_controls = ["block"]
  }
}

resource "azuread_conditional_access_policy" "require_phishing_resistant_admins" {
  display_name = "Require a security key for admins (all)"
  state        = "enabledForReportingButNotEnforced"

  conditions {
    client_app_types = ["all"]

    applications {
      included_applications = ["All"]
    }

    users {
      included_groups = [var.group_ids["admins"]]
      excluded_groups = [var.group_ids["emergency-access"], var.group_ids["service-accounts"]]
    }
  }

  grant_controls {
    operator                          = "OR"
    authentication_strength_policy_id = "/policies/authenticationStrengthPolicies/00000000-0000-0000-0000-000000000004"
  }
}
