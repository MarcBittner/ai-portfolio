provider "aws" {
  region                      = "us-east-1"
  access_key                  = "offline"
  secret_key                  = "offline"
  skip_credentials_validation = true
  skip_requesting_account_id  = true
  skip_metadata_api_check     = true
}

module "bid_gateway" {
  source        = "../../modules/ad_service"
  service       = "bid-gateway"
  team          = "bidding"
  env           = "prod"
  instance_type = "c7g.2xlarge"
  min_size      = 6
  max_size      = 24
  zones         = ["us-east-1a", "us-east-1b", "us-east-1c"]
}
