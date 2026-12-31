"""A made-up order system, as it might look right after a lift from a data center."""

DB_LITERAL = "change-me-made-up"

TEMPLATE = {
    "AWSTemplateFormatVersion": "2010-09-09",
    "Description": "Made-up example: an order system moved from a data center. Not a real system.",
    "Parameters": {
        "VpcId": {"Type": "AWS::EC2::VPC::Id"},
        "Subnets": {"Type": "List<AWS::EC2::Subnet::Id>"},
        "ImageId": {"Type": "AWS::EC2::Image::Id"},
    },
    "Resources": {
        "AppSecurityGroup": {"Type": "AWS::EC2::SecurityGroup", "Properties": {
            "GroupDescription": "application", "VpcId": {"Ref": "VpcId"},
            "SecurityGroupIngress": [
                {"IpProtocol": "tcp", "FromPort": 443, "ToPort": 443, "CidrIp": "0.0.0.0/0"},
                {"IpProtocol": "tcp", "FromPort": 22, "ToPort": 22, "CidrIp": "0.0.0.0/0"}]}},
        "LoadBalancer": {"Type": "AWS::ElasticLoadBalancingV2::LoadBalancer", "Properties": {
            "Subnets": {"Ref": "Subnets"}, "SecurityGroups": [{"Fn::GetAtt": ["AppSecurityGroup", "GroupId"]}]}},
        "LegacyBatchServer": {"Type": "AWS::EC2::Instance", "Properties": {
            "ImageId": {"Ref": "ImageId"}, "InstanceType": "m6i.large"}},
        "OrdersDatabase": {"Type": "AWS::RDS::DBInstance", "Properties": {
            "Engine": "postgres", "DBInstanceClass": "db.m6g.large", "AllocatedStorage": "100",
            "MasterUsername": "dbadmin", "MasterUserPassword": DB_LITERAL,
            "PubliclyAccessible": True, "BackupRetentionPeriod": 0}},
        "InvoiceBucket": {"Type": "AWS::S3::Bucket", "Properties": {}},
        "OrderQueue": {"Type": "AWS::SQS::Queue", "Properties": {"SqsManagedSseEnabled": True}},
        "ExportRole": {"Type": "AWS::IAM::Role", "Properties": {
            "AssumeRolePolicyDocument": {"Version": "2012-10-17", "Statement": [
                {"Effect": "Allow", "Principal": {"Service": "lambda.amazonaws.com"},
                 "Action": "sts:AssumeRole"}]},
            "Policies": [{"PolicyName": "export", "PolicyDocument": {"Version": "2012-10-17", "Statement": [
                {"Effect": "Allow", "Action": "s3:*", "Resource": "*"}]}}]}},
        "ExportFunction": {"Type": "AWS::Lambda::Function", "Properties": {
            "Runtime": "python3.12", "Handler": "index.handler",
            "Role": {"Fn::GetAtt": ["ExportRole", "Arn"]},
            "Code": {"ZipFile": "def handler(event, context):\n    return 'ok'\n"}}},
    },
}
