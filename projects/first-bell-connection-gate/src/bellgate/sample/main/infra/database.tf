resource "google_sql_database_instance" "core" {
  name             = "core-db"
  database_version = "POSTGRES_16"
  region           = "europe-west2"

  settings {
    tier              = "db-custom-2-7680"
    availability_type = "REGIONAL"

    database_flags {
      name  = "max_connections"
      value = "250"
    }
  }
}
