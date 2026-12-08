variable "cluster" { type = string }
variable "location" { type = string }

data "google_container_cluster" "this" {
  name     = var.cluster
  location = var.location
}
data "google_client_config" "this" {}

provider "kubernetes" {
  host                   = "https://${data.google_container_cluster.this.endpoint}"
  cluster_ca_certificate = base64decode(data.google_container_cluster.this.master_auth[0].cluster_ca_certificate)
  token                  = data.google_client_config.this.access_token
}

module "app" {
  source      = "../../modules/app"
  environment = "gcp"
  image       = var.image
}

variable "image" { type = string }
