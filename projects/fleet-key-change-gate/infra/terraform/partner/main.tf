variable "sensors" {
  type = set(string)
}

resource "aws_iam_user" "sensor" {
  for_each = var.sensors
  name     = "partner-${each.key}"
}

resource "aws_iam_access_key" "sensor" {
  for_each = var.sensors
  user     = aws_iam_user.sensor[each.key].name
}
