resource "google_compute_global_address" "database" {
  count         = var.database == "managed" ? 1 : 0
  name          = "${var.name}-db-range"
  purpose       = "VPC_PEERING"
  address_type  = "INTERNAL"
  prefix_length = 16
  network       = google_compute_network.network.id
}

resource "google_service_networking_connection" "database" {
  count                   = var.database == "managed" ? 1 : 0
  network                 = google_compute_network.network.id
  service                 = "servicenetworking.googleapis.com"
  reserved_peering_ranges = [google_compute_global_address.database[0].name]
}

resource "google_sql_database_instance" "database" {
  count            = var.database == "managed" ? 1 : 0
  name             = "${var.name}-db"
  database_version = "POSTGRES_16"
  region           = var.region
  depends_on       = [google_service_networking_connection.database]
  settings {
    tier              = "db-custom-2-4096"
    availability_type = "REGIONAL"
    ip_configuration {
      ipv4_enabled    = false
      private_network = google_compute_network.network.id
    }
    database_flags {
      name  = "cloudsql.iam_authentication"
      value = "on"
    }
  }
}

resource "google_sql_database" "database" {
  count    = var.database == "managed" ? 1 : 0
  name     = var.name
  instance = google_sql_database_instance.database[0].name
}

# The app signs in to the database as its own cloud identity, with no password.
resource "google_sql_user" "database" {
  count    = var.database == "managed" ? 1 : 0
  name     = "${var.name}-app@${var.project}.iam"
  instance = google_sql_database_instance.database[0].name
  type     = "CLOUD_IAM_SERVICE_ACCOUNT"
}
