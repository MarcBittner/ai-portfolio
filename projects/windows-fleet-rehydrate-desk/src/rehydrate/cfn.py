"""CloudFormation for a Windows fleet rehydrated from a golden AMI, plus the guardrail SCP and Jenkins job."""

from __future__ import annotations

import json

from .spec import FleetSpec

CW_AGENT = {
    "metrics": {
        "append_dimensions": {"AutoScalingGroupName": "${aws:AutoScalingGroupName}"},
        "aggregation_dimensions": [["AutoScalingGroupName"]],
        "metrics_collected": {
            "Memory": {"measurement": ["% Committed Bytes In Use"]},
            "Paging File": {"measurement": ["% Usage"], "resources": ["*"]},
            "LogicalDisk": {"measurement": ["% Free Space"], "resources": ["*"]},
        },
    }
}


def _sub(text: str) -> dict:
    return {"Fn::Sub": text}


def _ref(name: str) -> dict:
    return {"Ref": name}


def _user_data() -> str:
    # ${!x} is CloudFormation's escape for a literal ${x}.
    return "\n".join([
        "<powershell>",
        "$ErrorActionPreference = 'Stop'",
        "try {",
        "  Get-Disk | Where-Object PartitionStyle -eq 'RAW' | Initialize-Disk -PartitionStyle GPT -PassThru |",
        "    New-Partition -DriveLetter D -UseMaximumSize |",
        "    Format-Volume -FileSystem NTFS -AllocationUnitSize 65536 -Confirm:$false",
        "  powercfg /setactive SCHEME_MIN",
        "  & 'C:\\Program Files\\Amazon\\AmazonCloudWatchAgent\\amazon-cloudwatch-agent-ctl.ps1' -a fetch-config -m ec2 -s "
        "-c ssm:${AgentConfig}",
        "  if (-not (Test-NetConnection localhost -Port ${AppPort}).TcpTestSucceeded) { throw 'application port is closed' }",
        "  $code = 0",
        "} catch { Write-Output $_; $code = 1 }",
        "& 'C:\\Program Files\\Amazon\\cfn-bootstrap\\cfn-signal.exe' -e $code --stack ${AWS::StackName} "
        "--resource Fleet --region ${AWS::Region}",
        "</powershell>",
    ])


def _alarm(spec: FleetSpec, metric: str, namespace: str, threshold: int, why: str) -> dict:
    return {"Type": "AWS::CloudWatch::Alarm", "Properties": {
        "AlarmDescription": why, "Namespace": namespace, "MetricName": metric, "Statistic": "Average", "Period": 300,
        "EvaluationPeriods": 3, "Threshold": threshold, "ComparisonOperator": "GreaterThanThreshold",
        "Dimensions": [{"Name": "AutoScalingGroupName", "Value": _ref("Fleet")}], "AlarmActions": [_ref("AlertTopic")]}}


def _dashboard(spec: FleetSpec) -> dict:
    def widget(x: int, y: int, title: str, metric: list) -> dict:
        return {"type": "metric", "x": x, "y": y, "width": 12, "height": 6,
                "properties": {"title": title, "region": "${AWS::Region}", "period": 300, "metrics": [metric]}}

    asg = ["AutoScalingGroupName", "${Fleet}"]
    body = {"widgets": [
        widget(0, 0, "CPU", ["AWS/EC2", "CPUUtilization", *asg]),
        widget(12, 0, "Committed memory", ["CWAgent", "Memory % Committed Bytes In Use", *asg]),
        widget(0, 6, "Page file", ["CWAgent", "Paging File % Usage", *asg]),
        widget(12, 6, "Healthy targets", ["AWS/ApplicationELB", "HealthyHostCount", "TargetGroup",
                                          "${Targets.TargetGroupFullName}", "LoadBalancer",
                                          "${Balancer.LoadBalancerFullName}"]),
    ]}
    return {"Type": "AWS::CloudWatch::Dashboard",
            "Properties": {"DashboardName": _sub("${AWS::StackName}-ops"), "DashboardBody": _sub(json.dumps(body))}}


def template(spec: FleetSpec) -> dict:
    params = {
        "GoldenAmi": {"Type": "AWS::SSM::Parameter::Value<AWS::EC2::Image::Id>",
                      "Default": f"/golden-ami/windows-{spec.windows}/current"},
        "VpcId": {"Type": "AWS::EC2::VPC::Id"},
        "PrivateSubnets": {"Type": "List<AWS::EC2::Subnet::Id>"},
        "ClientCidr": {"Type": "String", "Default": "10.0.0.0/8"},
        "CertificateArn": {"Type": "String", "Description": "ACM certificate for the internal listener"},
        "PermissionsBoundaryArn": {"Type": "String", "Description": "Boundary owned by the security team"},
    }
    port = spec.port
    r: dict = {}
    r["AgentConfig"] = {"Type": "AWS::SSM::Parameter", "Properties": {
        "Name": _sub("AmazonCloudWatch-${AWS::StackName}"), "Type": "String", "Value": json.dumps(CW_AGENT)}}
    r["InstanceRole"] = {"Type": "AWS::IAM::Role", "Properties": {
        "AssumeRolePolicyDocument": {"Version": "2012-10-17", "Statement": [
            {"Effect": "Allow", "Principal": {"Service": "ec2.amazonaws.com"}, "Action": "sts:AssumeRole"}]},
        "PermissionsBoundary": _ref("PermissionsBoundaryArn"),
        "ManagedPolicyArns": [_sub("arn:${AWS::Partition}:iam::aws:policy/AmazonSSMManagedInstanceCore"),
                              _sub("arn:${AWS::Partition}:iam::aws:policy/CloudWatchAgentServerPolicy")],
        "Policies": [{"PolicyName": "signal-own-stack", "PolicyDocument": {"Version": "2012-10-17", "Statement": [
            {"Effect": "Allow", "Action": "cloudformation:SignalResource", "Resource": _ref("AWS::StackId")}]}}]}}
    r["InstanceProfile"] = {"Type": "AWS::IAM::InstanceProfile", "Properties": {"Roles": [_ref("InstanceRole")]}}
    r["BalancerGroup"] = {"Type": "AWS::EC2::SecurityGroup", "Properties": {
        "GroupDescription": "Internal load balancer", "VpcId": _ref("VpcId"),
        "SecurityGroupIngress": [{"IpProtocol": "tcp", "FromPort": 443, "ToPort": 443, "CidrIp": _ref("ClientCidr")}]}}
    r["FleetGroup"] = {"Type": "AWS::EC2::SecurityGroup", "Properties": {
        "GroupDescription": "Windows fleet: application port from the balancer only; admin through SSM, no RDP",
        "VpcId": _ref("VpcId"), "SecurityGroupIngress": [
            {"IpProtocol": "tcp", "FromPort": port, "ToPort": port, "SourceSecurityGroupId": _ref("BalancerGroup")}]}}
    volumes = [{"DeviceName": "/dev/sda1", "Ebs": {"VolumeSize": 100, "VolumeType": "gp3", "Encrypted": True}},
               {"DeviceName": "xvdf", "Ebs": {"VolumeSize": spec.data_gb, "VolumeType": "gp3", "Encrypted": True,
                                             "Iops": 6000 if spec.role == "batch" else 3000,
                                             "Throughput": 500 if spec.role == "batch" else 250}}]
    r["Launch"] = {"Type": "AWS::EC2::LaunchTemplate", "Properties": {"LaunchTemplateData": {
        "ImageId": _ref("GoldenAmi"), "InstanceType": spec.instance_type, "EbsOptimized": True,
        "IamInstanceProfile": {"Arn": {"Fn::GetAtt": ["InstanceProfile", "Arn"]}},
        "MetadataOptions": {"HttpTokens": "required", "HttpPutResponseHopLimit": 1},
        "SecurityGroupIds": [{"Fn::GetAtt": ["FleetGroup", "GroupId"]}],
        "BlockDeviceMappings": volumes,
        "TagSpecifications": [{"ResourceType": "instance", "Tags": [
            {"Key": "Name", "Value": spec.name}, {"Key": "Patch Group", "Value": _ref("AWS::StackName")}]}],
        "UserData": {"Fn::Base64": _sub(_user_data().replace("${AppPort}", str(port)))}}}}
    r["Balancer"] = {"Type": "AWS::ElasticLoadBalancingV2::LoadBalancer", "Properties": {
        "Scheme": "internal", "Type": "application", "Subnets": _ref("PrivateSubnets"),
        "SecurityGroups": [{"Fn::GetAtt": ["BalancerGroup", "GroupId"]}]}}
    r["Targets"] = {"Type": "AWS::ElasticLoadBalancingV2::TargetGroup", "Properties": {
        "VpcId": _ref("VpcId"), "Port": port, "Protocol": "HTTPS", "HealthCheckPath": "/health"}}
    r["Listener"] = {"Type": "AWS::ElasticLoadBalancingV2::Listener", "Properties": {
        "LoadBalancerArn": _ref("Balancer"), "Port": 443, "Protocol": "HTTPS",
        "SslPolicy": "ELBSecurityPolicy-TLS13-1-2-2021-06",
        "Certificates": [{"CertificateArn": _ref("CertificateArn")}],
        "DefaultActions": [{"Type": "forward", "TargetGroupArn": _ref("Targets")}]}}
    r["Fleet"] = {"Type": "AWS::AutoScaling::AutoScalingGroup", "DependsOn": "Listener", "Properties": {
        "MinSize": str(spec.min_size), "MaxSize": str(spec.max_size), "VPCZoneIdentifier": _ref("PrivateSubnets"),
        "LaunchTemplate": {"LaunchTemplateId": _ref("Launch"), "Version": {"Fn::GetAtt": ["Launch", "LatestVersionNumber"]}},
        "TargetGroupARNs": [_ref("Targets")], "HealthCheckType": "ELB", "HealthCheckGracePeriod": 900},
        "CreationPolicy": {"ResourceSignal": {"Count": spec.min_size, "Timeout": "PT30M"}},
        "UpdatePolicy": {"AutoScalingRollingUpdate": {
            "MinInstancesInService": spec.min_size if spec.max_size > spec.min_size else spec.min_size - 1,
            "MaxBatchSize": 1, "WaitOnResourceSignals": True, "PauseTime": "PT30M",
            "SuspendProcesses": ["AlarmNotification", "ScheduledActions", "AZRebalance"]}}}
    r["PatchBaseline"] = {"Type": "AWS::SSM::PatchBaseline", "Properties": {
        "Name": _sub("${AWS::StackName}-windows"), "OperatingSystem": "WINDOWS", "PatchGroups": [_ref("AWS::StackName")],
        "ApprovalRules": {"PatchRules": [{"ApproveAfterDays": 7, "PatchFilterGroup": {"PatchFilters": [
            {"Key": "CLASSIFICATION", "Values": ["CriticalUpdates", "SecurityUpdates"]}]}}]}}}
    r["PatchWindow"] = {"Type": "AWS::SSM::MaintenanceWindow", "Properties": {
        "Name": _sub("${AWS::StackName}-patch"), "Schedule": f"cron(0 0 6 ? * {spec.patch_day} *)",
        "Duration": 3, "Cutoff": 1, "AllowUnassociatedTargets": False}}
    r["PatchTarget"] = {"Type": "AWS::SSM::MaintenanceWindowTarget", "Properties": {
        "WindowId": _ref("PatchWindow"), "ResourceType": "INSTANCE",
        "Targets": [{"Key": "tag:Patch Group", "Values": [_ref("AWS::StackName")]}]}}
    # Report only: patches reach the fleet through a new golden AMI, never by mutating running servers.
    r["PatchScan"] = {"Type": "AWS::SSM::MaintenanceWindowTask", "Properties": {
        "WindowId": _ref("PatchWindow"), "TaskType": "RUN_COMMAND", "TaskArn": "AWS-RunPatchBaseline", "Priority": 1,
        "MaxConcurrency": "25%", "MaxErrors": "1",
        "Targets": [{"Key": "WindowTargetIds", "Values": [_ref("PatchTarget")]}],
        "TaskInvocationParameters": {"MaintenanceWindowRunCommandParameters": {"Parameters": {"Operation": ["Scan"]}}}}}
    r["AlertTopic"] = {"Type": "AWS::SNS::Topic", "Properties": {"KmsMasterKeyId": "alias/aws/sns"}}
    r["MemoryAlarm"] = _alarm(spec, "Memory % Committed Bytes In Use", "CWAgent", 85, "Committed memory high: size up")
    r["CpuAlarm"] = _alarm(spec, "CPUUtilization", "AWS/EC2", 90 if spec.role == "batch" else 75, "CPU sustained high")
    r["Dashboard"] = _dashboard(spec)
    return {"AWSTemplateFormatVersion": "2010-09-09",
            "Description": f"{spec.name}: Windows Server {spec.windows} {spec.role} fleet rebuilt from a golden AMI",
            "Parameters": params, "Resources": r}


def guardrail_scp() -> dict:
    def deny(sid: str, action: str, resource: str, condition: dict) -> dict:
        return {"Sid": sid, "Effect": "Deny", "Action": action, "Resource": resource, "Condition": condition}

    return {"Version": "2012-10-17", "Statement": [
        deny("RequireImdsV2", "ec2:RunInstances", "arn:aws:ec2:*:*:instance/*",
             {"StringNotEquals": {"ec2:MetadataHttpTokens": "required"}}),
        deny("RequireEncryptedVolumes", "ec2:RunInstances", "arn:aws:ec2:*:*:volume/*",
             {"Bool": {"ec2:Encrypted": "false"}}),
        deny("RolesNeedTheBoundary", "iam:CreateRole", "*",
             {"ArnNotLike": {"iam:PermissionsBoundary": "arn:aws:iam::*:policy/fleet-boundary"}}),
    ]}


def jenkinsfile(spec: FleetSpec) -> str:
    stack = spec.name
    return f"""pipeline {{
  agent any
  options {{ disableConcurrentBuilds(); timeout(time: 4, unit: 'HOURS') }}
  parameters {{ string(name: 'AMI_ID', description: 'Candidate golden AMI (output of the image build)') }}
  environment {{ PARAM = '/golden-ami/windows-{spec.windows}/current'; STACK = '{stack}' }}
  stages {{
    stage('Validate') {{ steps {{
      sh 'cfn-lint fleet.template.json'
      sh 'aws cloudformation validate-template --template-body file://fleet.template.json'
    }} }}
    stage('Canary') {{ steps {{
      sh 'python3 canary.py --ami "$AMI_ID" --stack "$STACK-canary" --checks port,service,eventlog,diskperf'
    }} }}
    stage('Approve') {{ steps {{ input message: "Roll ${{params.AMI_ID}} into ${{env.STACK}}?", ok: 'Rehydrate' }} }}
    stage('Rehydrate') {{ steps {{
      sh 'aws ssm get-parameter --name "$PARAM" --query Parameter.Value --output text > previous-ami'
      sh 'aws ssm put-parameter --name "$PARAM" --type String --overwrite --value "$AMI_ID"'
      sh 'aws cloudformation deploy --stack-name "$STACK" --template-file fleet.template.json --capabilities CAPABILITY_IAM'
    }} }}
  }}
  post {{
    failure {{ sh '''
      [ -f previous-ami ] || exit 0
      aws ssm put-parameter --name "$PARAM" --type String --overwrite --value "$(cat previous-ami)"
    ''' }}
    always {{ sh 'aws cloudformation delete-stack --stack-name "$STACK-canary" || true' }}
  }}
}}
"""
