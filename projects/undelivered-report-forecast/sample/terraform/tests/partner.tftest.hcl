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
      birch   = "old"
      cedar   = "old"
      dogwood = "new"
      elm     = "new"
      fir     = "old"
      hazel   = "old"
      juniper = "new"
      linden  = "old"
    }
  }
}

run "apply_0" {
  command = apply
  variables {
    profile_by_partner = {
      alder   = "new"
      birch   = "old"
      cedar   = "old"
      dogwood = "new"
      elm     = "new"
      fir     = "old"
      hazel   = "old"
      juniper = "new"
      linden  = "old"
    }
  }
}

run "step_1" {
  command = plan
  variables {
    profile_by_partner = {
      alder   = "new"
      birch   = "old"
      cedar   = "old"
      dogwood = "new"
      elm     = "new"
      fir     = "new"
      hazel   = "old"
      juniper = "new"
      linden  = "old"
    }
  }
}

run "apply_1" {
  command = apply
  variables {
    profile_by_partner = {
      alder   = "new"
      birch   = "old"
      cedar   = "old"
      dogwood = "new"
      elm     = "new"
      fir     = "new"
      hazel   = "old"
      juniper = "new"
      linden  = "old"
    }
  }
}

run "step_2" {
  command = plan
  variables {
    profile_by_partner = {
      alder   = "new"
      birch   = "old"
      cedar   = "old"
      dogwood = "new"
      elm     = "new"
      fir     = "new"
      hazel   = "new"
      juniper = "new"
      linden  = "old"
    }
  }
}

run "apply_2" {
  command = apply
  variables {
    profile_by_partner = {
      alder   = "new"
      birch   = "old"
      cedar   = "old"
      dogwood = "new"
      elm     = "new"
      fir     = "new"
      hazel   = "new"
      juniper = "new"
      linden  = "old"
    }
  }
}

run "step_3" {
  command = plan
  variables {
    profile_by_partner = {
      alder   = "new"
      birch   = "old"
      cedar   = "new"
      dogwood = "new"
      elm     = "new"
      fir     = "new"
      hazel   = "new"
      juniper = "new"
      linden  = "old"
    }
  }
}

run "apply_3" {
  command = apply
  variables {
    profile_by_partner = {
      alder   = "new"
      birch   = "old"
      cedar   = "new"
      dogwood = "new"
      elm     = "new"
      fir     = "new"
      hazel   = "new"
      juniper = "new"
      linden  = "old"
    }
  }
}

run "step_4" {
  command = plan
  variables {
    profile_by_partner = {
      alder   = "new"
      birch   = "old"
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

run "apply_4" {
  command = apply
  variables {
    profile_by_partner = {
      alder   = "new"
      birch   = "old"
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

run "step_5" {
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

run "apply_5" {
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
