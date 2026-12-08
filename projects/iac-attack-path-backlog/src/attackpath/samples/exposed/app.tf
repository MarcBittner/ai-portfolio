resource "aws_instance" "booking_web" {
  ami                         = "ami-00000000000000000"
  instance_type               = "t3.medium"
  associate_public_ip_address = true
  vpc_security_group_ids      = [aws_security_group.web.id]
  iam_instance_profile        = aws_iam_instance_profile.booking.name
  user_data                   = <<EOT
export DB_HOST=${aws_db_instance.member_records.address}
export DB_PASSWORD=${var.records_db_password}
EOT
}

resource "aws_iam_role" "booking" {
  name = "booking-web"
}

resource "aws_iam_instance_profile" "booking" {
  role = aws_iam_role.booking.name
}

resource "aws_iam_role_policy" "booking" {
  role = aws_iam_role.booking.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      { Effect = "Allow", Action = ["s3:GetObject", "s3:ListBucket"], Resource = "*" },
      { Effect = "Allow", Action = "secretsmanager:GetSecretValue", Resource = "*" }
    ]
  })
}

# Member support assistant: a model with tool access, reachable without a login.
resource "aws_lambda_function" "support_assistant" {
  function_name = "support-assistant"
  role          = aws_iam_role.assistant.arn
  handler       = "app.handler"
  runtime       = "python3.12"
  environment {
    variables = {
      MODEL_ID          = "example-chat-model"
      TRANSCRIPT_BUCKET = aws_s3_bucket.session_transcripts.id
    }
  }
}

resource "aws_lambda_function_url" "support_assistant" {
  function_name      = aws_lambda_function.support_assistant.function_name
  authorization_type = "NONE"
}

resource "aws_iam_role" "assistant" {
  name = "support-assistant"
}

resource "aws_iam_role_policy" "assistant" {
  role = aws_iam_role.assistant.id
  policy = jsonencode({
    Statement = [
      { Effect = "Allow", Action = "s3:GetObject", Resource = "${aws_s3_bucket.session_transcripts.arn}/*" }
    ]
  })
}
