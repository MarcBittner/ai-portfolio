terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "6.75.0"
    }
  }
}

provider "aws" {
  region                      = "eu-west-1"
  access_key                  = "x"
  secret_key                  = "x"
  skip_credentials_validation = true
  skip_requesting_account_id  = true
  skip_metadata_api_check     = true
}

resource "aws_cloudformation_stack" "release" {
  name = "mailer-release-settings"
  template_body = jsonencode({
    Parameters = {
      Subject = {
        Type    = "AWS::SSM::Parameter::Value<String>"
        Default = "/platform/mailer/release-subject"
      }
    }
    Resources = {
      Marker = { Type = "AWS::CloudFormation::WaitConditionHandle" }
    }
    Outputs = {
      Subject = { Value = { Ref = "Subject" } }
    }
  })
}

resource "aws_iam_role" "release" {
  name = "mailer-release"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Federated = "arn:aws:iam::111122223333:oidc-provider/token.actions.githubusercontent.com" }
      Action    = "sts:AssumeRoleWithWebIdentity"
      Condition = {
        StringEquals = { "token.actions.githubusercontent.com:aud" = "sts.amazonaws.com" }
        StringLike   = { "token.actions.githubusercontent.com:sub" = aws_cloudformation_stack.release.outputs["Subject"] }
      }
    }]
  })
}
