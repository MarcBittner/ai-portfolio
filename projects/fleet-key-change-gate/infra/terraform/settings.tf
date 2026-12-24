# The settings service hands each sensor its newest key. It reads all of them from one secret.
resource "aws_secretsmanager_secret" "sensor_keys" {
  name = "evidence/sensor-keys"
}

resource "aws_secretsmanager_secret_version" "sensor_keys" {
  secret_id     = aws_secretsmanager_secret.sensor_keys.id
  secret_string = jsonencode({ for name, key in aws_iam_access_key.sensor : name => { id = key.id, secret = key.secret } })
}

resource "kubernetes_deployment_v1" "settings" {
  metadata {
    name      = "settings"
    namespace = "evidence"
  }
  spec {
    replicas = 2
    selector {
      match_labels = { app = "settings" }
    }
    template {
      metadata {
        labels      = { app = "settings" }
        annotations = { "evidence/secret-version" = aws_secretsmanager_secret_version.sensor_keys.version_id }
      }
      spec {
        container {
          name  = "settings"
          image = "registry.example.internal/settings:1.0.0"
          env {
            name  = "SENSOR_KEYS_SECRET"
            value = aws_secretsmanager_secret.sensor_keys.arn
          }
        }
      }
    }
  }
}
