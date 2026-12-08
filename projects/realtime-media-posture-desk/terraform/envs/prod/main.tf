module "media_platform_baseline" {
  source = "../../modules/media-platform-baseline"
  tenants = ["t-orchard", "t-harbor"]
  clusters = {
    media_us = { role_arn = "arn:aws:iam::111122223333:role/eks", subnet_ids = [] }
    media_eu = { role_arn = "arn:aws:iam::111122223333:role/eks", subnet_ids = [] }
  }
  vpc_cidr            = "10.20.0.0/16"
  corp_cidr           = "198.51.100.0/24"
  rotation_lambda_arn = "arn:aws:lambda:us-east-1:111122223333:function:rotate"
  tags                = { owner = "platform-security", managed_by = "terraform" }
}
