resource "aws_apigatewayv2_api" "app" {
  name          = "irrigation-${var.env}-app"
  protocol_type = "HTTP"
}
