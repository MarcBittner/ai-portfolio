resource "google_storage_bucket" "bid_logs" {
  name     = "bid-logs"
  location = "US"
  encryption {
    default_kms_key_name = google_kms_crypto_key.bid_logs.id
  }
}

resource "google_compute_firewall" "debug" {
  name          = "debug-ssh"
  network       = "ads-prod"
  source_ranges = ["35.235.240.0/20"]
  allow {
    protocol = "tcp"
    ports    = ["22"]
  }
}
