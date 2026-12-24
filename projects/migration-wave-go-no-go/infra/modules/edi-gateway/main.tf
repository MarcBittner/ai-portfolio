variable "project" {
  type = string
}

variable "zone" {
  type = string
}

variable "network" {
  type = string
}

resource "google_service_account" "gateway" {
  project      = var.project
  account_id   = "edi-gateway"
  display_name = "Partner file gateway"
}

resource "google_compute_instance" "gateway" {
  project      = var.project
  name         = "edi-gateway"
  zone         = var.zone
  machine_type = "n2-standard-4"
  tags         = ["edi-gateway"]
  boot_disk {
    initialize_params {
      image = "projects/parcel-build/global/images/edi-gateway-20261130"
    }
  }
  network_interface {
    network = var.network
    access_config {}
  }
  shielded_instance_config {
    enable_secure_boot = true
  }
  metadata = {
    enable-oslogin = "TRUE"
  }
  service_account {
    email  = google_service_account.gateway.email
    scopes = ["cloud-platform"]
  }
}

resource "google_compute_firewall" "sftp" {
  project       = var.project
  name          = "edi-sftp"
  network       = var.network
  direction     = "INGRESS"
  source_ranges = ["0.0.0.0/0"]
  target_tags   = ["edi-gateway"]
  allow {
    protocol = "tcp"
    ports    = ["22"]
  }
}
