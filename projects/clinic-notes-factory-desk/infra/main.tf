# Made-up clinic-notes product: recordings wait in a queue, workers turn them into notes.

resource "aws_kms_key" "patient_data" {
  enable_key_rotation = true
}

resource "aws_s3_bucket" "visit_audio" {
  bucket = "made-up-clinic-visit-audio"
  tags   = { data = "patient" }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "visit_audio" {
  bucket = aws_s3_bucket.visit_audio.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm     = "aws:kms"
      kms_master_key_id = aws_kms_key.patient_data.arn
    }
  }
}

resource "aws_s3_bucket_public_access_block" "visit_audio" {
  bucket                  = aws_s3_bucket.visit_audio.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_sqs_queue" "visit_audio_failed" {
  name              = "visit-audio-failed"
  kms_master_key_id = aws_kms_key.patient_data.arn
  tags              = { data = "patient" }
}

resource "aws_sqs_queue" "visit_audio" {
  name                       = "visit-audio"
  kms_master_key_id          = aws_kms_key.patient_data.arn
  visibility_timeout_seconds = 600
  redrive_policy = {
    deadLetterTargetArn = aws_sqs_queue.visit_audio_failed.arn
    maxReceiveCount     = 3
  }
  tags = { data = "patient" }
}

module "note_worker" {
  source     = "./modules/worker"
  image      = "note-worker:41"
  cpu        = 1024
  memory     = 2048
  queue_url  = aws_sqs_queue.visit_audio.url
  log_group  = aws_cloudwatch_log_group.note_worker.name
  log_fields = ["job_id", "recording_seconds", "status", "duration_ms"]
}

resource "aws_appautoscaling_target" "note_worker" {
  service_namespace = "ecs"
  resource_id       = "service/clinic/note-worker"
  min_capacity      = 2
  max_capacity      = 4
}

resource "aws_cloudwatch_log_group" "note_worker" {
  name              = "/clinic/note-worker"
  retention_in_days = 400
  kms_key_id        = aws_kms_key.patient_data.arn
}

resource "aws_cloudwatch_metric_alarm" "queue_age" {
  alarm_name          = "visit-audio-oldest-message"
  namespace           = "AWS/SQS"
  metric_name         = "ApproximateAgeOfOldestMessage"
  dimensions          = { QueueName = "visit-audio" }
  comparison_operator = "GreaterThanThreshold"
  threshold           = 900
  period              = 60
  evaluation_periods  = 3
}

data "aws_iam_policy_document" "note_worker" {
  statement {
    actions   = ["sqs:ReceiveMessage", "sqs:DeleteMessage"]
    resources = [aws_sqs_queue.visit_audio.arn]
  }
  statement {
    actions   = ["s3:GetObject"]
    resources = ["${aws_s3_bucket.visit_audio.arn}/*"]
  }
  statement {
    actions   = ["kms:Decrypt"]
    resources = [aws_kms_key.patient_data.arn]
  }
}
