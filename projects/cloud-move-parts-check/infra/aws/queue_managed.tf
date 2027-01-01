resource "aws_sqs_queue" "queue_dead" {
  count      = var.queue == "managed" ? 1 : 0
  name       = "${var.name}-jobs-dead.fifo"
  fifo_queue = true
}

resource "aws_sqs_queue" "queue_jobs" {
  count                       = var.queue == "managed" ? 1 : 0
  name                        = "${var.name}-jobs.fifo"
  fifo_queue                  = true
  content_based_deduplication = true
  sqs_managed_sse_enabled     = true
  redrive_policy = jsonencode({
    deadLetterTargetArn = aws_sqs_queue.queue_dead[0].arn
    maxReceiveCount     = 5
  })
}
