import { CfnOutput, Duration, RemovalPolicy, Stack, type StackProps } from "aws-cdk-lib";
import { HttpApi, HttpMethod } from "aws-cdk-lib/aws-apigatewayv2";
import { HttpIamAuthorizer } from "aws-cdk-lib/aws-apigatewayv2-authorizers";
import { HttpLambdaIntegration } from "aws-cdk-lib/aws-apigatewayv2-integrations";
import { Alarm, ComparisonOperator, TreatMissingData } from "aws-cdk-lib/aws-cloudwatch";
import { AttributeType, BillingMode, Table } from "aws-cdk-lib/aws-dynamodb";
import { Architecture, Code, Function, Runtime, Tracing } from "aws-cdk-lib/aws-lambda";
import { SqsEventSource } from "aws-cdk-lib/aws-lambda-event-sources";
import { FilterPattern, MetricFilter } from "aws-cdk-lib/aws-logs";
import { Queue, QueueEncryption } from "aws-cdk-lib/aws-sqs";
import type { Construct } from "constructs";
import { MAX_RECEIVES, MONITORS, SERVICE } from "../src/ops.ts";

export class TurnoverDeskStack extends Stack {
  constructor(scope: Construct, id: string, props: StackProps & { code?: Code } = {}) {
    super(scope, id, props);
    const code = props.code ?? Code.fromAsset("dist/lambda");

    const dlq = new Queue(this, "DeadLetters", { queueName: `${SERVICE}-dlq`, retentionPeriod: Duration.days(14), encryption: QueueEncryption.SQS_MANAGED });
    const queue = new Queue(this, "Messages", {
      queueName: `${SERVICE}-messages`,
      visibilityTimeout: Duration.seconds(360),
      encryption: QueueEncryption.SQS_MANAGED,
      deadLetterQueue: { queue: dlq, maxReceiveCount: MAX_RECEIVES },
    });
    const table = new Table(this, "WorkOrders", {
      partitionKey: { name: "id", type: AttributeType.STRING },
      billingMode: BillingMode.PAY_PER_REQUEST,
      pointInTimeRecoverySpecification: { pointInTimeRecoveryEnabled: true },
      removalPolicy: RemovalPolicy.RETAIN,
    });

    const fn = (name: string, handler: string, timeout: number, environment: Record<string, string>) =>
      new Function(this, name, {
        functionName: `${SERVICE}-${name.toLowerCase()}`,
        runtime: Runtime.NODEJS_22_X,
        architecture: Architecture.ARM_64,
        handler, code, environment,
        timeout: Duration.seconds(timeout),
        memorySize: 256,
        tracing: Tracing.ACTIVE,
      });
    const ingest = fn("Ingest", "lambda.api", 5, { QUEUE_URL: queue.queueUrl });
    const triage = fn("Triage", "lambda.worker", 60, { TABLE: table.tableName, LLM_GATEWAY_URL: this.node.tryGetContext("llmGatewayUrl") ?? "" });

    queue.grantSendMessages(ingest);
    table.grant(triage, "dynamodb:GetItem", "dynamodb:PutItem");
    triage.addEventSource(new SqsEventSource(queue, { batchSize: 5, maxConcurrency: 5, reportBatchItemFailures: true }));

    const api = new HttpApi(this, "Api", { apiName: SERVICE, defaultAuthorizer: new HttpIamAuthorizer() });
    api.addRoutes({ path: "/messages", methods: [HttpMethod.POST], integration: new HttpLambdaIntegration("IngestRoute", ingest) });

    const alarm = (key: (typeof MONITORS)[number]["key"], metric: ReturnType<Queue["metric"]>) => {
      const m = MONITORS.find((x) => x.key === key)!;
      new Alarm(this, `Alarm-${key}`, {
        alarmName: `${SERVICE}-${m.runbook}`, alarmDescription: `${m.name}. docs/runbook.md#${m.runbook}`,
        metric, threshold: m.over, evaluationPeriods: 1,
        comparisonOperator: ComparisonOperator.GREATER_THAN_THRESHOLD, treatMissingData: TreatMissingData.NOT_BREACHING,
      });
    };
    alarm("dlqDepth", dlq.metricApproximateNumberOfMessagesVisible({ statistic: "Maximum" }));
    // A reported batch item failure is not a Lambda error, so failures are counted from the log line.
    const failed = new MetricFilter(this, "TriageFailed", {
      logGroup: triage.logGroup, filterPattern: FilterPattern.stringValue("$.event", "=", "triage_failed"),
      metricNamespace: SERVICE, metricName: "triage_failed",
    });
    alarm("failures", failed.metric({ statistic: "Sum" }));

    new CfnOutput(this, "ApiUrl", { value: api.apiEndpoint });
  }
}
