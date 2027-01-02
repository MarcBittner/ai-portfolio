resource "aws_iam_role_policy" "platform_sync" {
  name = "platform_sync_lake"
  role = "platform_sync"

  policy = <<-JSON
    {
      "Version": "2012-10-17",
      "Statement": [
        {
          "Effect": "Allow",
          "Action": [
            "glue:GetDatabase",
            "glue:GetTable",
            "glue:GetPartitions",
            "lakeformation:GetDataAccess"
          ],
          "Resource": "*"
        },
        {
          "Effect": "Allow",
          "Action": [
            "s3:GetObject",
            "s3:PutObject"
          ],
          "Resource": "arn:aws:s3:::pump-platform-staging-example/*"
        }
      ]
    }
  JSON
}

resource "aws_iam_role_policy" "maintenance_planner" {
  name = "maintenance_planner_lake"
  role = "maintenance_planner"

  policy = <<-JSON
    {
      "Version": "2012-10-17",
      "Statement": [
        {
          "Effect": "Allow",
          "Action": [
            "glue:GetDatabase",
            "glue:GetTable",
            "glue:GetPartitions",
            "lakeformation:GetDataAccess"
          ],
          "Resource": "*"
        }
      ]
    }
  JSON
}

resource "aws_iam_role_policy" "field_analyst" {
  name = "field_analyst_lake"
  role = "field_analyst"

  policy = <<-JSON
    {
      "Version": "2012-10-17",
      "Statement": [
        {
          "Effect": "Allow",
          "Action": [
            "glue:GetDatabase",
            "glue:GetTable",
            "glue:GetPartitions",
            "lakeformation:GetDataAccess"
          ],
          "Resource": "*"
        }
      ]
    }
  JSON
}

resource "aws_iam_role_policy" "finance_analyst" {
  name = "finance_analyst_lake"
  role = "finance_analyst"

  policy = <<-JSON
    {
      "Version": "2012-10-17",
      "Statement": [
        {
          "Effect": "Allow",
          "Action": [
            "glue:GetDatabase",
            "glue:GetTable",
            "glue:GetPartitions",
            "lakeformation:GetDataAccess"
          ],
          "Resource": "*"
        }
      ]
    }
  JSON
}

resource "aws_iam_role_policy" "sales_desk" {
  name = "sales_desk_lake"
  role = "sales_desk"

  policy = <<-JSON
    {
      "Version": "2012-10-17",
      "Statement": [
        {
          "Effect": "Allow",
          "Action": [
            "glue:GetDatabase",
            "glue:GetTable",
            "glue:GetPartitions",
            "lakeformation:GetDataAccess"
          ],
          "Resource": "*"
        }
      ]
    }
  JSON
}

resource "aws_iam_role_policy" "support_desk" {
  name = "support_desk_lake"
  role = "support_desk"

  policy = <<-JSON
    {
      "Version": "2012-10-17",
      "Statement": [
        {
          "Effect": "Allow",
          "Action": [
            "glue:GetDatabase",
            "glue:GetTable",
            "glue:GetPartitions",
            "lakeformation:GetDataAccess"
          ],
          "Resource": "*"
        }
      ]
    }
  JSON
}

resource "aws_iam_role_policy" "payroll_clerk" {
  name = "payroll_clerk_lake"
  role = "payroll_clerk"

  policy = <<-JSON
    {
      "Version": "2012-10-17",
      "Statement": [
        {
          "Effect": "Allow",
          "Action": [
            "glue:GetDatabase",
            "glue:GetTable",
            "glue:GetPartitions",
            "lakeformation:GetDataAccess"
          ],
          "Resource": "*"
        }
      ]
    }
  JSON
}

resource "aws_iam_role_policy" "pipeline_engineer" {
  name = "pipeline_engineer_lake"
  role = "pipeline_engineer"

  policy = <<-JSON
    {
      "Version": "2012-10-17",
      "Statement": [
        {
          "Effect": "Allow",
          "Action": [
            "glue:GetDatabase",
            "glue:GetTable",
            "glue:GetPartitions",
            "lakeformation:GetDataAccess"
          ],
          "Resource": "*"
        },
        {
          "Effect": "Allow",
          "Action": [
            "s3:GetObject",
            "s3:PutObject"
          ],
          "Resource": "arn:aws:s3:::pump-lake-example/*"
        }
      ]
    }
  JSON
}
