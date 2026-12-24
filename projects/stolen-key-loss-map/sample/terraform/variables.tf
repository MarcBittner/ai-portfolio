variable "account" {
  type    = string
  default = "111122223333" # the example account number of the AWS documentation
}

variable "redeem_cap" {
  type    = number
  default = 300000
}

# One KMS key for each entry, and the role that signs with it.
variable "holders" {
  type = map(string)
  default = {
    mint       = "mint-service"
    redeem     = "payout-service"
    allowlist  = "compliance"
    price      = "price-service"
    operations = "operations-on-duty"
    treasury   = "treasury"
    admin      = "founders"
    swap       = "swap-service"
    watcher    = "watcher"
  }
}

# Which KMS key signs for which key of the design.
variable "slots" {
  type = map(string)
  default = {
    mint             = "mint"
    redeem           = "redeem"
    allowlist        = "allowlist"
    price            = "price"
    operations       = "operations"
    second-signature = "operations"
    admin            = "admin"
    swap             = "swap"
    watcher          = "watcher"
  }
}
