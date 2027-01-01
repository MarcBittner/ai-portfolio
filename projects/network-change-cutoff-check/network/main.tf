terraform {
  required_providers {
    netlab = {
      source  = "local/netlab"
      version = "1.0.0"
    }
  }
}

# The provider reads the device service address from NETLAB_URL.
provider "netlab" {}
