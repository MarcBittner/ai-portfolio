variable "region" {
  type    = string
  default = "us-west1"
}

variable "project_numbers" {
  type = map(string)
  default = {
    parcel-core-prod  = "410000000101"
    parcel-media-prod = "410000000102"
    parcel-pay-prod   = "410000000103"
    parcel-edge-prod  = "410000000104"
  }
}

# The switches below are the pull requests of the wave. The defaults are the wave as first planned.

variable "claims_image_digest" {
  type    = string
  default = "sha256:5b1f0c7e9a42d3868c1e7f20ab94d6153ee8c07fb2a96d41c3570e8b9f61d2a4"
}

variable "media_perimeter_enforced" {
  type    = bool
  default = false
}

variable "route_planner_dataplane_v2" {
  type    = bool
  default = false
}

variable "driver_pay_key" {
  type    = bool
  default = true
}

variable "label_signer_scope" {
  description = "Where label-render may sign as a service account: project, address-sync or self"
  type        = string
  default     = "project"
}

variable "include_edi_gateway" {
  type    = bool
  default = true
}
