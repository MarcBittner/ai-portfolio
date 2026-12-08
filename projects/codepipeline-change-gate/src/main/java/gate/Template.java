package gate;

/** CloudFormation for one pipeline: CodeStar Connections (Bitbucket) -> CodeBuild -> change approval -> CodeDeploy ECS blue/green. */
public final class Template {
    private Template() {}

    public static String render(Spec s) {
        StringBuilder b = new StringBuilder("""
            AWSTemplateFormatVersion: '2010-09-09'
            Description: @SERVICE@ release pipeline for @ENV@ (Bitbucket source, CodeBuild gates, CodeDeploy ECS blue/green)
            Parameters:
              BitbucketConnectionArn: {Type: String}
              BitbucketRepository: {Type: String, Default: acme/@SERVICE@}
              ArtifactBucket: {Type: String}
              ImageRepositoryName: {Type: String, Default: @SERVICE@}
              ClusterName: {Type: String}
              EcsServiceName: {Type: String, Default: @SERVICE@}
              ProdListenerArn: {Type: String}
              TestListenerArn: {Type: String}
              BlueTargetGroupName: {Type: String}
              GreenTargetGroupName: {Type: String}
            """);
        if (s.changeApproval()) {
            b.append("""
                  ChangeLambdaBucket: {Type: String}
                  ChangeLambdaKey: {Type: String, Default: change-bridge.jar}
                  ServiceNowSecretArn: {Type: String}
                """);
        }
        b.append("""
            Resources:
              BuildRole:
                Type: AWS::IAM::Role
                Properties:
                  AssumeRolePolicyDocument:
                    Version: '2012-10-17'
                    Statement:
                      - {Effect: Allow, Principal: {Service: codebuild.amazonaws.com}, Action: 'sts:AssumeRole'}
                  Policies:
                    - PolicyName: build
                      PolicyDocument:
                        Version: '2012-10-17'
                        Statement:
                          - {Effect: Allow, Action: ['logs:CreateLogGroup', 'logs:CreateLogStream', 'logs:PutLogEvents'], Resource: !Sub 'arn:${AWS::Partition}:logs:${AWS::Region}:${AWS::AccountId}:log-group:/aws/codebuild/*'}
                          - {Effect: Allow, Action: ['s3:GetObject', 's3:PutObject'], Resource: !Sub 'arn:${AWS::Partition}:s3:::${ArtifactBucket}/*'}
                          - {Effect: Allow, Action: 'ecr:GetAuthorizationToken', Resource: '*'}
                          - {Effect: Allow, Action: ['ecr:BatchCheckLayerAvailability', 'ecr:InitiateLayerUpload', 'ecr:UploadLayerPart', 'ecr:CompleteLayerUpload', 'ecr:PutImage'], Resource: !Sub 'arn:${AWS::Partition}:ecr:${AWS::Region}:${AWS::AccountId}:repository/${ImageRepositoryName}'}
              BuildProject:
                Type: AWS::CodeBuild::Project
                Properties:
                  Name: @SERVICE@-@ENV@-build
                  ServiceRole: !GetAtt BuildRole.Arn
                  Artifacts: {Type: CODEPIPELINE}
                  Environment:
                    Type: LINUX_CONTAINER
                    ComputeType: BUILD_GENERAL1_SMALL
                    Image: aws/codebuild/amazonlinux2-x86_64-standard:5.0
                    PrivilegedMode: true
                    EnvironmentVariables:
                      - {Name: REPOSITORY_URI, Value: !Sub '${AWS::AccountId}.dkr.ecr.${AWS::Region}.${AWS::URLSuffix}/${ImageRepositoryName}'}
                  Source:
                    Type: CODEPIPELINE
                    BuildSpec: |
                      version: 0.2
                      phases:
                        build:
                          commands:
                            - ./gradlew build jacocoTestReport
            """);
        if (s.sonar()) {
            b.append("                - ./gradlew sonar -Dsonar.qualitygate.wait=true  # coverage floor " + s.coverageMin() + "%\n");
        }
        if (s.checkmarx()) {
            b.append("                - cx scan create --project-name @SERVICE@ -s . --branch @BRANCH@ --threshold 'sast-critical=1;sast-high=1'\n");
        }
        b.append("""
                            - docker build -t $REPOSITORY_URI:$CODEBUILD_RESOLVED_SOURCE_VERSION .
                            - aws ecr get-login-password | docker login --username AWS --password-stdin ${REPOSITORY_URI%/*}
                            - docker push $REPOSITORY_URI:$CODEBUILD_RESOLVED_SOURCE_VERSION
                            - 'printf ''{"ImageURI":"%s"}'' $REPOSITORY_URI:$CODEBUILD_RESOLVED_SOURCE_VERSION > imageDetail.json'
                      artifacts:
                        files: [appspec.yaml, taskdef.json, imageDetail.json]
              DeployRole:
                Type: AWS::IAM::Role
                Properties:
                  AssumeRolePolicyDocument:
                    Version: '2012-10-17'
                    Statement:
                      - {Effect: Allow, Principal: {Service: codedeploy.amazonaws.com}, Action: 'sts:AssumeRole'}
                  ManagedPolicyArns: [!Sub 'arn:${AWS::Partition}:iam::aws:policy/AWSCodeDeployRoleForECS']
              DeployApp:
                Type: AWS::CodeDeploy::Application
                Properties: {ApplicationName: @SERVICE@-@ENV@, ComputePlatform: ECS}
              ErrorRateAlarm:
                Type: AWS::CloudWatch::Alarm
                Properties:
                  AlarmName: @SERVICE@-@ENV@-5xx
                  Namespace: AWS/ApplicationELB
                  MetricName: HTTPCode_Target_5XX_Count
                  Statistic: Sum
                  Period: 60
                  EvaluationPeriods: 2
                  Threshold: 10
                  ComparisonOperator: GreaterThanThreshold
                  TreatMissingData: notBreaching
              DeploymentGroup:
                Type: AWS::CodeDeploy::DeploymentGroup
                Properties:
                  ApplicationName: !Ref DeployApp
                  DeploymentGroupName: @SERVICE@-@ENV@-bluegreen
                  ServiceRoleArn: !GetAtt DeployRole.Arn
                  DeploymentConfigName: @CONFIG@
                  DeploymentStyle: {DeploymentType: BLUE_GREEN, DeploymentOption: WITH_TRAFFIC_CONTROL}
                  ECSServices:
                    - {ClusterName: !Ref ClusterName, ServiceName: !Ref EcsServiceName}
                  BlueGreenDeploymentConfiguration:
                    DeploymentReadyOption: {ActionOnTimeout: CONTINUE_DEPLOYMENT}
                    TerminateBlueInstancesOnDeploymentSuccess: {Action: TERMINATE, TerminationWaitTimeInMinutes: 30}
                  LoadBalancerInfo:
                    TargetGroupPairInfoList:
                      - TargetGroups: [{Name: !Ref BlueTargetGroupName}, {Name: !Ref GreenTargetGroupName}]
                        ProdTrafficRoute: {ListenerArns: [!Ref ProdListenerArn]}
                        TestTrafficRoute: {ListenerArns: [!Ref TestListenerArn]}
                  AlarmConfiguration:
                    Enabled: true
                    Alarms: [{Name: !Ref ErrorRateAlarm}]
                  AutoRollbackConfiguration:
                    Enabled: true
                    Events: [DEPLOYMENT_FAILURE, DEPLOYMENT_STOP_ON_ALARM]
            """);
        if (s.changeApproval()) {
            b.append("""
                  ApprovalTopic:
                    Type: AWS::SNS::Topic
                  BridgeRole:
                    Type: AWS::IAM::Role
                    Properties:
                      AssumeRolePolicyDocument:
                        Version: '2012-10-17'
                        Statement:
                          - {Effect: Allow, Principal: {Service: lambda.amazonaws.com}, Action: 'sts:AssumeRole'}
                      ManagedPolicyArns: [!Sub 'arn:${AWS::Partition}:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole']
                      Policies:
                        - PolicyName: change-bridge
                          PolicyDocument:
                            Version: '2012-10-17'
                            Statement:
                              - {Effect: Allow, Action: 'secretsmanager:GetSecretValue', Resource: !Ref ServiceNowSecretArn}
                              - {Effect: Allow, Action: 'codepipeline:PutApprovalResult', Resource: !Sub 'arn:${AWS::Partition}:codepipeline:${AWS::Region}:${AWS::AccountId}:@SERVICE@-@ENV@/*'}
                  ChangeBridge:
                    Type: AWS::Lambda::Function
                    Properties:
                      Runtime: java21
                      Handler: gate.ChangeBridge::handleRequest
                      Role: !GetAtt BridgeRole.Arn
                      Timeout: 60
                      MemorySize: 512
                      Code: {S3Bucket: !Ref ChangeLambdaBucket, S3Key: !Ref ChangeLambdaKey}
                      Environment:
                        Variables: {SERVICENOW_SECRET_ARN: !Ref ServiceNowSecretArn}
                  BridgeInvoke:
                    Type: AWS::Lambda::Permission
                    Properties: {Action: 'lambda:InvokeFunction', FunctionName: !Ref ChangeBridge, Principal: sns.amazonaws.com, SourceArn: !Ref ApprovalTopic}
                  BridgeSubscription:
                    Type: AWS::SNS::Subscription
                    Properties: {TopicArn: !Ref ApprovalTopic, Protocol: lambda, Endpoint: !GetAtt ChangeBridge.Arn}
                """);
        }
        b.append("""
              PipelineRole:
                Type: AWS::IAM::Role
                Properties:
                  AssumeRolePolicyDocument:
                    Version: '2012-10-17'
                    Statement:
                      - {Effect: Allow, Principal: {Service: codepipeline.amazonaws.com}, Action: 'sts:AssumeRole'}
                  Policies:
                    - PolicyName: pipeline
                      PolicyDocument:
                        Version: '2012-10-17'
                        Statement:
                          - {Effect: Allow, Action: 'codestar-connections:UseConnection', Resource: !Ref BitbucketConnectionArn}
                          - {Effect: Allow, Action: ['s3:GetObject', 's3:PutObject'], Resource: !Sub 'arn:${AWS::Partition}:s3:::${ArtifactBucket}/*'}
                          - {Effect: Allow, Action: ['codebuild:StartBuild', 'codebuild:BatchGetBuilds'], Resource: !GetAtt BuildProject.Arn}
                          - {Effect: Allow, Action: ['codedeploy:CreateDeployment', 'codedeploy:GetDeployment', 'codedeploy:GetDeploymentConfig', 'codedeploy:GetApplicationRevision', 'codedeploy:RegisterApplicationRevision'], Resource: !Sub 'arn:${AWS::Partition}:codedeploy:${AWS::Region}:${AWS::AccountId}:*'}
                          - {Effect: Allow, Action: 'ecs:RegisterTaskDefinition', Resource: '*'}
            """);
        if (s.changeApproval()) {
            b.append("              - {Effect: Allow, Action: 'sns:Publish', Resource: !Ref ApprovalTopic}\n");
        }
        b.append("""
              Pipeline:
                Type: AWS::CodePipeline::Pipeline
                Properties:
                  Name: @SERVICE@-@ENV@
                  PipelineType: V2
                  RoleArn: !GetAtt PipelineRole.Arn
                  ArtifactStore: {Type: S3, Location: !Ref ArtifactBucket}
                  Stages:
                    - Name: Source
                      Actions:
                        - Name: Bitbucket
                          ActionTypeId: {Category: Source, Owner: AWS, Provider: CodeStarSourceConnection, Version: '1'}
                          Configuration: {ConnectionArn: !Ref BitbucketConnectionArn, FullRepositoryId: !Ref BitbucketRepository, BranchName: @BRANCH@}
                          OutputArtifacts: [{Name: source}]
                    - Name: BuildAndScan
                      Actions:
                        - Name: CodeBuild
                          ActionTypeId: {Category: Build, Owner: AWS, Provider: CodeBuild, Version: '1'}
                          Configuration: {ProjectName: !Ref BuildProject}
                          InputArtifacts: [{Name: source}]
                          OutputArtifacts: [{Name: build}]
            """);
        if (s.changeApproval()) {
            b.append("""
                        - Name: ChangeApproval
                          Actions:
                            - Name: ServiceNowChange
                              ActionTypeId: {Category: Approval, Owner: AWS, Provider: Manual, Version: '1'}
                              Configuration: {NotificationArn: !Ref ApprovalTopic, CustomData: '@SERVICE@ to @ENV@ needs an approved ServiceNow change'}
                """);
        }
        b.append("""
                    - Name: Deploy
                      Actions:
                        - Name: BlueGreen
                          ActionTypeId: {Category: Deploy, Owner: AWS, Provider: CodeDeployToECS, Version: '1'}
                          Configuration:
                            ApplicationName: !Ref DeployApp
                            DeploymentGroupName: !Ref DeploymentGroup
                            TaskDefinitionTemplateArtifact: build
                            AppSpecTemplateArtifact: build
                            Image1ArtifactName: build
                            Image1ContainerName: IMAGE1_NAME
                          InputArtifacts: [{Name: build}]
            """);
        return b.toString()
                .replace("@SERVICE@", s.service())
                .replace("@ENV@", s.environment())
                .replace("@BRANCH@", s.branch())
                .replace("@CONFIG@", deployConfig(s.strategy()));
    }

    public static String deployConfig(String strategy) {
        return switch (strategy) {
            case "linear" -> "CodeDeployDefault.ECSLinear10PercentEvery1Minutes";
            case "all-at-once" -> "CodeDeployDefault.ECSAllAtOnce";
            default -> "CodeDeployDefault.ECSCanary10Percent5Minutes";
        };
    }
}
