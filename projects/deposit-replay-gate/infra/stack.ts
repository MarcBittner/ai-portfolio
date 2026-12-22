import { Duration, Stack, type StackProps } from 'aws-cdk-lib';
import { Alarm } from 'aws-cdk-lib/aws-cloudwatch';
import { Code, Function, Runtime } from 'aws-cdk-lib/aws-lambda';
import { SqsEventSource } from 'aws-cdk-lib/aws-lambda-event-sources';
import { Queue } from 'aws-cdk-lib/aws-sqs';
import { Secret } from 'aws-cdk-lib/aws-secretsmanager';
import type { Construct } from 'constructs';

export class DepositStack extends Stack {
  constructor(scope: Construct, id: string, props: StackProps & { code: Code }) {
    super(scope, id, props);
    const dead = new Queue(this, 'DeadEvents', { retentionPeriod: Duration.days(14) });
    const events = new Queue(this, 'PartnerEvents', {
      visibilityTimeout: Duration.seconds(180),
      deadLetterQueue: { queue: dead, maxReceiveCount: 5 },
    });
    const secret = new Secret(this, 'Connection');
    const consumer = new Function(this, 'ApplyEvents', {
      runtime: Runtime.NODEJS_22_X,
      handler: 'lambda.handler',
      code: props.code,
      timeout: Duration.seconds(30),
      environment: {
        MONGO_URL: secret.secretValueFromJson('mongoUrl').unsafeUnwrap(),
        PARTNER_SECRET: secret.secretValueFromJson('partnerSecret').unsafeUnwrap(),
      },
    });
    consumer.addEventSource(new SqsEventSource(events, { batchSize: 10, reportBatchItemFailures: true }));
    new Alarm(this, 'StuckMoney', {
      metric: dead.metricApproximateNumberOfMessagesVisible(),
      threshold: 1,
      evaluationPeriods: 1,
      alarmDescription: 'A partner event could not be applied',
    });
  }
}
