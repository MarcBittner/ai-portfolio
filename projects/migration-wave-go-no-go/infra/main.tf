locals {
  registry = "us-west1-docker.pkg.dev/parcel-build/wave"
  keys     = "projects/parcel-keys-prod/locations/us-west1/keyRings/wave/cryptoKeys"
}

module "address_book" {
  source  = "./modules/address-book"
  project = "parcel-core-prod"
  region  = var.region
  kms_key = "${local.keys}/address-book"
  image   = "${local.registry}/address-sync@sha256:0f6c2d9b7e18a4355dd0c1f98e7b26a4493fbe1d5c80a7726e3b9d14f05c8a61"
}

module "tracking_api" {
  source  = "./modules/tracking-api"
  project = "parcel-core-prod"
  region  = var.region
  image   = "${local.registry}/tracking-api@sha256:a91d4e7720bc83f5164de90a7c2bf8315d06ea94c7b1f2380e5da6497cb3f012"
}

module "label_render" {
  source             = "./modules/label-render"
  project            = "parcel-core-prod"
  region             = var.region
  image              = "${local.registry}/label-render@sha256:c37e5a0192fd4b6887a1ce5b30d9f27416be8053da7c4f91e26b0d38a5f4719c"
  signer_scope       = var.label_signer_scope
  address_sync_email = module.address_book.service_account_email
}

module "depot_scan_ingest" {
  source  = "./modules/depot-scan-ingest"
  project = "parcel-core-prod"
  region  = var.region
  image   = "${local.registry}/depot-scan-ingest@sha256:62e8b4f1d73a09c5ef21746b8a0dc935e7f4c1b2089a6d53174ecb08f29d5a3e"
}

module "proof_archive" {
  source  = "./modules/proof-archive"
  project = "parcel-media-prod"
  region  = var.region
  kms_key = "${local.keys}/proof-archive"
}

module "claims_portal" {
  source       = "./modules/claims-portal"
  project      = "parcel-media-prod"
  region       = var.region
  image        = "${local.registry}/claims-portal@${var.claims_image_digest}"
  proof_bucket = module.proof_archive.bucket
}

module "route_planner" {
  source       = "./modules/route-planner"
  project      = "parcel-core-prod"
  region       = var.region
  network      = google_compute_network.core.name
  dataplane_v2 = var.route_planner_dataplane_v2
}

module "edi_gateway" {
  count   = var.include_edi_gateway ? 1 : 0
  source  = "./modules/edi-gateway"
  project = "parcel-edge-prod"
  zone    = "${var.region}-a"
  network = google_compute_network.hybrid.name
}

module "driver_pay" {
  source  = "./modules/driver-pay"
  project = "parcel-pay-prod"
  region  = var.region
  kms_key = "${local.keys}/driver-pay"
  image   = "${local.registry}/driver-pay@sha256:e40b97c1fa5d28630b7ec914ad8f35762c90eb18d4a37f05b6128ecd93f7a05b"
  hr_key  = var.driver_pay_key
}
