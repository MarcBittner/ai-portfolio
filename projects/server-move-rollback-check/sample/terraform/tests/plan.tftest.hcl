# terraform test -json -verbose prints the plan that sample/plan.json is taken from.
mock_provider "azurerm" {
  override_resource {
    target = azurerm_public_ip.egress
    values = { ip_address = "198.51.100.24" }
  }
}

run "as_it_runs_today" {
  command = apply
  variables {
    zones = ["1", "2", "3"]
  }
}

run "what_the_code_would_do" {
  command = plan
}
