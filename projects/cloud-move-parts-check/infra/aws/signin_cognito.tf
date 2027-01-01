resource "aws_cognito_user_pool" "signin" {
  count = var.signin == "cognito" ? 1 : 0
  name  = "${var.name}-users"
}

resource "aws_cognito_user_pool_client" "signin" {
  count           = var.signin == "cognito" ? 1 : 0
  name            = "${var.name}-web"
  user_pool_id    = aws_cognito_user_pool.signin[0].id
  generate_secret = false
}
