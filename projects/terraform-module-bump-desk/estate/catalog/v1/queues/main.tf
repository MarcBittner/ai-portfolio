variable "prefix" { type = string }
variable "kms_key_arn" { type = string }

resource "aws_sqs_queue" "inbound_dlq" {
  name                      = "${var.prefix}-inbound-dlq"
  message_retention_seconds = 345600
  kms_master_key_id         = var.kms_key_arn
}

resource "aws_sqs_queue" "outbound_dlq" {
  name                      = "${var.prefix}-outbound-dlq"
  message_retention_seconds = 345600
  kms_master_key_id         = var.kms_key_arn
}

resource "aws_sqs_queue" "inbound" {
  name              = "${var.prefix}-inbound"
  kms_master_key_id = var.kms_key_arn
  redrive_policy    = jsonencode({ deadLetterTargetArn = aws_sqs_queue.inbound_dlq.arn, maxReceiveCount = 5 })
}

resource "aws_sqs_queue" "outbound" {
  name              = "${var.prefix}-outbound"
  kms_master_key_id = var.kms_key_arn
  redrive_policy    = jsonencode({ deadLetterTargetArn = aws_sqs_queue.outbound_dlq.arn, maxReceiveCount = 5 })
}

output "inbound_queue_url" { value = aws_sqs_queue.inbound.url }
output "outbound_queue_url" { value = aws_sqs_queue.outbound.url }
