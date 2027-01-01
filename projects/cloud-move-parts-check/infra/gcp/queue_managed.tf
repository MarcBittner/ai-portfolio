resource "google_pubsub_topic" "queue_jobs" {
  count = var.queue == "managed" ? 1 : 0
  name  = "${var.name}-jobs"
}

resource "google_pubsub_topic" "queue_dead" {
  count = var.queue == "managed" ? 1 : 0
  name  = "${var.name}-jobs-dead"
}

resource "google_pubsub_subscription" "queue_jobs" {
  count                   = var.queue == "managed" ? 1 : 0
  name                    = "${var.name}-worker"
  topic                   = google_pubsub_topic.queue_jobs[0].id
  enable_message_ordering = true
  dead_letter_policy {
    dead_letter_topic     = google_pubsub_topic.queue_dead[0].id
    max_delivery_attempts = 5
  }
}
