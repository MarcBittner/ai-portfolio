resource "aws_iam_user" "sensor" {
  for_each = var.sensors
  name     = "${var.user_prefix}-${each.key}"
  tags     = var.user_tags
}

resource "aws_iam_access_key" "sensor" {
  for_each = var.sensors
  user     = aws_iam_user.sensor[each.key].name

  lifecycle {
    create_before_destroy = true
  }
}
