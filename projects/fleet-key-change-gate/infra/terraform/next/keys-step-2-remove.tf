# Step 2. Apply only after the gate has seen that no sensor uses an old key.
resource "aws_iam_user" "sensor_next" {
  for_each = var.sensors
  name     = "evidence-${each.key}"
}

resource "aws_iam_access_key" "sensor_next" {
  for_each = var.sensors
  user     = aws_iam_user.sensor_next[each.key].name
}
