variable "prefix" { type = string }
variable "kms_key_arn" { type = string }
variable "queues" { type = set(string) }

# Two weeks, so a message that fails on a Friday is still there after a holiday.
resource "aws_sqs_queue" "dead_letter" {
  for_each                  = var.queues
  name                      = "${var.prefix}-${each.key}-dlq"
  message_retention_seconds = 1209600
  kms_master_key_id         = var.kms_key_arn
}

resource "aws_sqs_queue" "this" {
  for_each          = var.queues
  name              = "${var.prefix}-${each.key}"
  kms_master_key_id = var.kms_key_arn
  redrive_policy    = jsonencode({ deadLetterTargetArn = aws_sqs_queue.dead_letter[each.key].arn, maxReceiveCount = 5 })
}

output "queue_urls" { value = { for name, queue in aws_sqs_queue.this : name => queue.url } }
