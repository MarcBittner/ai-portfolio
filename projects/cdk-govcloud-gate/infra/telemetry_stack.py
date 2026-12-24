"""An invented test-range telemetry platform. Each name in `fixes` switches one finding off."""

from aws_cdk import App, CfnOutput, DefaultStackSynthesizer, Duration, RemovalPolicy, Stack
from aws_cdk import aws_cloudfront as cloudfront
from aws_cdk import aws_cloudtrail as cloudtrail
from aws_cdk import aws_ec2 as ec2
from aws_cdk import aws_eks as eks
from aws_cdk import aws_elasticloadbalancingv2 as elb
from aws_cdk import aws_guardduty as guardduty
from aws_cdk import aws_iam as iam
from aws_cdk import aws_rds as rds
from aws_cdk import aws_s3 as s3
from aws_cdk import aws_ssm as ssm


class TelemetryStack(Stack):
    def __init__(self, app: App, fixes: frozenset[str]):
        super().__init__(
            app,
            "Telemetry",
            synthesizer=DefaultStackSynthesizer(generate_bootstrap_version_rule=False),
            analytics_reporting=False,
        )
        vpc = ec2.Vpc(self, "Vpc", max_azs=2, nat_gateways=2)
        if "s3_endpoint" in fixes:
            vpc.add_gateway_endpoint("S3", service=ec2.GatewayVpcEndpointAwsService.S3)
        if "flow_logs" in fixes:
            vpc.add_flow_log("FlowLog")

        hardened = {}
        if "bucket" in fixes:
            hardened = {
                "encryption": s3.BucketEncryption.KMS_MANAGED,
                "enforce_ssl": True,
                "block_public_access": s3.BlockPublicAccess.BLOCK_ALL,
            }
        data = s3.Bucket(self, "TelemetryData", removal_policy=RemovalPolicy.RETAIN, **hardened)

        db_fixed = "database" in fixes
        rds.DatabaseInstance(
            self, "RunsDb",
            engine=rds.DatabaseInstanceEngine.postgres(version=rds.PostgresEngineVersion.VER_16),
            instance_type=ec2.InstanceType("m6i.large"),
            vpc=vpc,
            allocated_storage=500,
            storage_encrypted=db_fixed,
            multi_az=db_fixed,
            backup_retention=Duration.days(30 if db_fixed else 1),
        )

        role = iam.Role(self, "IngestRole", assumed_by=iam.ServicePrincipal("ec2.amazonaws.com"))
        iam.Policy(self, "IngestAccess", roles=[role], statements=[
            iam.PolicyStatement(actions=["s3:PutObject", "s3:GetObject"], resources=[data.arn_for_objects("*")])
            if "least_privilege" in fixes
            else iam.PolicyStatement(actions=["s3:*"], resources=["*"])
        ])
        config_arn = (
            self.format_arn(service="ssm", resource="parameter", resource_name="ingest/*")
            if "partition_arn" in fixes
            else "arn:aws:ssm:*:*:parameter/ingest/*"
        )
        iam.Policy(self, "ConfigRead", roles=[role], statements=[
            iam.PolicyStatement(actions=["ssm:GetParameter"], resources=[config_arn])
        ])
        registry = (
            f"{self.account}.dkr.ecr.{self.region}.{self.url_suffix}"
            if "region" in fixes
            else "123456789012.dkr.ecr.us-east-1.amazonaws.com"
        )
        ssm.StringParameter(self, "IngestImage", string_value=f"{registry}/ingest:stable")

        eks_role = iam.Role(self, "ClusterRole", assumed_by=iam.ServicePrincipal("eks.amazonaws.com"))
        eks.CfnCluster(
            self, "Cluster",
            role_arn=eks_role.role_arn,
            resources_vpc_config=eks.CfnCluster.ResourcesVpcConfigProperty(
                subnet_ids=[s.subnet_id for s in vpc.private_subnets],
                endpoint_private_access=True,
                endpoint_public_access="eks_private" not in fixes,
            ),
        )

        alb = elb.ApplicationLoadBalancer(self, "Dashboard", vpc=vpc, internet_facing=True)
        page = elb.ListenerAction.fixed_response(200, message_body="ok")
        if "tls" in fixes:
            alb.add_listener("Https", port=443, default_action=page,
                             certificates=[elb.ListenerCertificate.from_arn(
                                 self.format_arn(service="acm", resource="certificate", resource_name="dashboard"))],
                             ssl_policy=elb.SslPolicy.FIPS_TLS13_12)
        else:
            alb.add_listener("Http", port=80, default_action=page)

        if "no_cloudfront" not in fixes:
            cloudfront.CfnDistribution(self, "DashboardCdn", distribution_config={
                "enabled": True,
                "origins": [{"id": "alb", "domainName": alb.load_balancer_dns_name,
                             "customOriginConfig": {"originProtocolPolicy": "http-only"}}],
                "defaultCacheBehavior": {"targetOriginId": "alb", "viewerProtocolPolicy": "allow-all"},
            })

        ec2.CfnVolume(self, "BuildCache", availability_zone=vpc.availability_zones[0], size=1000,
                      encrypted=True, volume_type="gp3" if "gp3" in fixes else "gp2")

        if "audit_trail" in fixes:
            logs = s3.Bucket(self, "TrailLogs", removal_policy=RemovalPolicy.RETAIN,
                             encryption=s3.BucketEncryption.KMS_MANAGED, enforce_ssl=True,
                             block_public_access=s3.BlockPublicAccess.BLOCK_ALL)
            cloudtrail.Trail(self, "Trail", bucket=logs, is_multi_region_trail=True, enable_file_validation=True)
        if "guardduty" in fixes:
            guardduty.CfnDetector(self, "Detector", enable=True)
        CfnOutput(self, "DataBucket", value=data.bucket_name)


def synth(fixes: frozenset[str] = frozenset()) -> dict:
    app = App()
    TelemetryStack(app, fixes)
    return app.synth().get_stack_by_name("Telemetry").template
