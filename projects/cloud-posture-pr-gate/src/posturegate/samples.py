"""Synthetic pull requests for a delivery-robot fleet's cloud account."""

CLIPS_BAD = """resource "aws_s3_bucket" "robot_clips" {
  bucket = "fleet-camera-clips"
}

resource "aws_s3_bucket_public_access_block" "robot_clips" {
  bucket                  = aws_s3_bucket.robot_clips.id
  block_public_acls       = false
  block_public_policy     = false
  ignore_public_acls      = false
  restrict_public_buckets = false
}

resource "aws_iam_role_policy" "clip_uploader" {
  name   = "clip-uploader"
  role   = aws_iam_role.clip_uploader.id
  policy = <<JSON
    {
      "Version": "2012-10-17",
      "Statement": [{"Effect": "Allow", "Action": "*", "Resource": "*"}]
    }
JSON
}
"""

TELEOP = """resource "aws_security_group" "teleop" {
  name = "teleop-api"

  ingress {
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  ingress {
    from_port   = 22
    to_port     = 22
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_lb" "teleop" {
  name     = "teleop-public"
  internal = false
}

resource "aws_db_instance" "trip_history" {
  identifier     = "trip-history"
  engine         = "postgres"
  instance_class = "db.t4g.medium"
}
"""

PLANNER_TF = """resource "google_storage_bucket_iam_member" "map_tiles" {
  bucket = "route-planner-map-tiles"
  role   = "roles/storage.objectViewer"
  member = "allUsers"
}
"""

PLANNER_K8S = """apiVersion: apps/v1
kind: Deployment
metadata:
  name: route-planner
spec:
  template:
    spec:
      hostNetwork: true
      containers:
        - name: planner
          image: registry.example.com/route-planner:1.8.2
          securityContext:
            privileged: true
"""

CLIPS_GOOD = """resource "aws_s3_bucket" "robot_clips" {
  bucket = "fleet-camera-clips"
}

resource "aws_s3_bucket_public_access_block" "robot_clips" {
  bucket                  = aws_s3_bucket.robot_clips.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_iam_role_policy" "clip_uploader" {
  name   = "clip-uploader"
  role   = aws_iam_role.clip_uploader.id
  policy = <<JSON
    {
      "Version": "2012-10-17",
      "Statement": [{
        "Effect": "Allow",
        "Action": ["s3:PutObject"],
        "Resource": "arn:aws:s3:::fleet-camera-clips/*"
      }]
    }
JSON
}
"""

USAGE = {
    "aws_iam_role_policy.clip_uploader": {
        "actions": ["s3:PutObject", "s3:AbortMultipartUpload"],
        "resources": ["arn:aws:s3:::fleet-camera-clips/*"],
    }
}

SAMPLES = {
    "214": {"title": "#214 Share robot camera clips with a mapping vendor",
            "files": {"storage.tf": CLIPS_BAD}, "usage": USAGE},
    "215": {"title": "#215 Expose the teleoperation API",
            "files": {"teleop.tf": TELEOP}, "usage": {}},
    "216": {"title": "#216 Move the route planner to GKE",
            "files": {"gcp.tf": PLANNER_TF, "planner.yaml": PLANNER_K8S}, "usage": {}},
    "217": {"title": "#217 Share camera clips, done safely",
            "files": {"storage.tf": CLIPS_GOOD}, "usage": USAGE},
}
