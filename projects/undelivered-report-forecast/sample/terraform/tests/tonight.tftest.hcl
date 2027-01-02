# Written by sample/build_plans.py.
mock_provider "aws" {}

run "start" {
  command = apply
  variables {
    profile_by_partner = {
      alder   = "old"
      birch   = "old"
      cedar   = "old"
      dogwood = "old"
      elm     = "old"
      fir     = "old"
      hazel   = "old"
      juniper = "old"
      linden  = "old"
    }
  }
}

run "step_0" {
  command = plan
  variables {
    profile_by_partner = {
      alder   = "new"
      birch   = "new"
      cedar   = "new"
      dogwood = "new"
      elm     = "new"
      fir     = "new"
      hazel   = "new"
      juniper = "new"
      linden  = "new"
    }
  }
}

run "apply_0" {
  command = apply
  variables {
    profile_by_partner = {
      alder   = "new"
      birch   = "new"
      cedar   = "new"
      dogwood = "new"
      elm     = "new"
      fir     = "new"
      hazel   = "new"
      juniper = "new"
      linden  = "new"
    }
  }
}
