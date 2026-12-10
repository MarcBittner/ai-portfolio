"""Fictional stacks for a classroom-supplies fundraising site. `live` is what a describe call would return today."""

from __future__ import annotations

CORE = """AWSTemplateFormatVersion: "2010-09-09"
Description: Core of the classroom requests site. First written years ago, edited by hand since.
Parameters:
  VpcId:
    Type: AWS::EC2::VPC::Id
    Default: vpc-0a1b2c3d
  DbPassword:
    Type: String
    NoEcho: true
Resources:
  DonationsDb:
    Type: AWS::RDS::DBInstance
    Properties:
      DBInstanceIdentifier: donations-prod
      Engine: postgres
      EngineVersion: "12.19"
      DBInstanceClass: db.t3.medium
      AllocatedStorage: 200
      MasterUsername: donations
      MasterUserPassword: !Ref DbPassword
      BackupRetentionPeriod: 7
  WebSecurityGroup:
    Type: AWS::EC2::SecurityGroup
    Properties:
      GroupName: classroom-web
      GroupDescription: Web tier
      VpcId: !Ref VpcId
      SecurityGroupIngress:
        - {IpProtocol: tcp, FromPort: 443, ToPort: 443, CidrIp: 0.0.0.0/0}
  GiftEventsQueue:
    Type: AWS::SQS::Queue
    Properties:
      QueueName: gift-events
  ClassroomPhotos:
    Type: AWS::S3::Bucket
    Properties:
      BucketName: classroom-photos-prod
      VersioningConfiguration: {Status: Enabled}
      Tags:
        - {Key: team, Value: web}
"""

CORE_LIVE = {
    "DonationsDb": {"id": "donations-prod", "identifier": "donations-prod", "engine": "postgres", "engine_version": "12.19", "instance_class": "db.r6g.large",
                    "allocated_storage": 200, "username": "donations", "storage_encrypted": True, "multi_az": False, "backup_retention_period": 14,
                    "deletion_protection": False, "publicly_accessible": False, "tags": {"aws:cloudformation:stack-name": "classroom-core"}},
    "WebSecurityGroup": {"id": "sg-04f1c9e2a7", "name": "classroom-web", "description": "Web tier", "vpc_id": "vpc-0a1b2c3d",
                         "ingress": [{"protocol": "tcp", "from_port": 443, "to_port": 443, "cidr_blocks": ["0.0.0.0/0"]},
                                     {"protocol": "tcp", "from_port": 22, "to_port": 22, "cidr_blocks": ["0.0.0.0/0"]}], "tags": {}},
    "GiftEventsQueue": {"id": "https://sqs.us-east-1.amazonaws.com/111111111111/gift-events", "name": "gift-events", "fifo_queue": False,
                        "visibility_timeout_seconds": 180, "message_retention_seconds": 345600, "tags": {}},
    "ClassroomPhotos": {"id": "classroom-photos-prod", "bucket": "classroom-photos-prod", "versioning": "Enabled", "tags": {"team": "web", "cost-center": "program"}},
}

REPORTS = """Resources:
  ImpactReports:
    Type: AWS::S3::Bucket
    Properties:
      BucketName: impact-reports-prod
      VersioningConfiguration: {Status: Enabled}
  ReportJobs:
    Type: AWS::SQS::Queue
    Properties:
      QueueName: report-jobs
      VisibilityTimeout: 300
"""

REPORTS_LIVE = {
    "ImpactReports": {"id": "impact-reports-prod", "bucket": "impact-reports-prod", "versioning": "Enabled", "tags": {}},
    "ReportJobs": {"id": "https://sqs.us-east-1.amazonaws.com/111111111111/report-jobs", "name": "report-jobs", "fifo_queue": False,
                   "visibility_timeout_seconds": 300, "message_retention_seconds": 345600, "tags": {}},
}

NOTIFY = """Resources:
  TeacherNotices:
    Type: AWS::SNS::Topic
    Properties:
      TopicName: teacher-notices
      DisplayName: Teacher notices
  NoticeQueue:
    Type: AWS::SQS::Queue
    Properties:
      QueueName: teacher-notice-queue
  WarmupHook:
    Type: Custom::MailWarmup
    Properties:
      ServiceToken: !GetAtt WarmupFunction.Arn
"""

NOTIFY_LIVE = {
    "TeacherNotices": {"id": "arn:aws:sns:us-east-1:111111111111:teacher-notices", "name": "teacher-notices", "display_name": "Classroom news", "tags": {}},
    "NoticeQueue": {"id": "https://sqs.us-east-1.amazonaws.com/111111111111/teacher-notice-queue", "name": "teacher-notice-queue", "fifo_queue": False,
                    "visibility_timeout_seconds": 30, "message_retention_seconds": 345600, "tags": {}},
}

SAMPLES = {
    "core": {"title": "Core stack: database, web firewall, queue, photo storage (changed by hand over the years)", "template": CORE, "live": CORE_LIVE},
    "reports": {"title": "Reports stack: nobody has touched it", "template": REPORTS, "live": REPORTS_LIVE},
    "notify": {"title": "Notifications stack: contains a custom resource", "template": NOTIFY, "live": NOTIFY_LIVE},
}
