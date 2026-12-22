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
  source_ranges = ["0.0.0.0/0"]
  allow {
    protocol = "tcp"
    ports    = ["22"]
  }
}

resource "google_service_account_key" "bidder" {
  service_account_id = google_service_account.bidder.name
}
