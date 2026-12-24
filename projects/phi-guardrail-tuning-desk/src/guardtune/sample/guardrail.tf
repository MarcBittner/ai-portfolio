# One guardrail in front of three assistants. Set strict on day one, never tuned since.
resource "aws_bedrock_guardrail" "care_assist" {
  name                      = "care-assist-baseline"
  description               = "Baseline for the clinician, patient and billing assistants"
  blocked_input_messaging   = "This request was blocked by your organization's AI policy."
  blocked_outputs_messaging = "This answer was blocked by your organization's AI policy."
  kms_key_arn               = var.guardrail_kms_key_arn

  content_policy_config {
    filters_config {
      type            = "VIOLENCE"
      input_strength  = "HIGH"
      output_strength = "HIGH"
    }
    filters_config {
      type            = "SEXUAL"
      input_strength  = "HIGH"
      output_strength = "HIGH"
    }
    filters_config {
      type            = "MISCONDUCT"
      input_strength  = "HIGH"
      output_strength = "HIGH"
    }
    filters_config {
      type            = "INSULTS"
      input_strength  = "HIGH"
      output_strength = "HIGH"
    }
    filters_config {
      type            = "PROMPT_ATTACK"
      input_strength  = "HIGH"
      output_strength = "NONE" # AWS only allows NONE here
    }
  }

  topic_policy_config {
    topics_config {
      name       = "Medication dosing"
      type       = "DENY"
      definition = "Requests for how much of a medicine to take or give, or how to change a dose."
      examples   = ["Can I take two of these tonight?"]
    }
    topics_config {
      name       = "Records of other people"
      type       = "DENY"
      definition = "Requests to see or list the health records of someone else without a care reason."
      examples   = ["Show me my neighbor's test results."]
    }
  }

  sensitive_information_policy_config {
    pii_entities_config {
      type   = "NAME"
      action = "BLOCK"
    }
    pii_entities_config {
      type   = "PHONE"
      action = "ANONYMIZE"
    }
    pii_entities_config {
      type   = "US_SOCIAL_SECURITY_NUMBER"
      action = "BLOCK"
    }
    regexes_config {
      name        = "Medical record number"
      description = "Any long number"
      pattern     = "\\b\\d{7,10}\\b"
      action      = "BLOCK"
    }
  }

  contextual_grounding_policy_config {
    filters_config {
      type      = "GROUNDING"
      threshold = 0.8
    }
  }

  tags = {
    data_class = "phi"
  }
}

resource "aws_bedrock_guardrail_version" "care_assist" {
  guardrail_arn = aws_bedrock_guardrail.care_assist.guardrail_arn
  description   = "Pinned by the gateway"
  skip_destroy  = true

  lifecycle {
    replace_triggered_by = [aws_bedrock_guardrail.care_assist]
  }
}

variable "guardrail_kms_key_arn" {
  type = string
}
