# Step 1. The old users and keys stay exactly as they are.
resource "aws_iam_user" "sensor" {
  for_each = var.sensors
  name     = "ingest-${each.key}"
}

resource "aws_iam_access_key" "sensor" {
  for_each = var.sensors
  user     = aws_iam_user.sensor[each.key].name
}

# The new name comes as a second user with its own key, next to the old one.
resource "aws_iam_user" "sensor_next" {
  for_each = var.sensors
  name     = "evidence-${each.key}"
}

resource "aws_iam_access_key" "sensor_next" {
  for_each = var.sensors
  user     = aws_iam_user.sensor_next[each.key].name
}
