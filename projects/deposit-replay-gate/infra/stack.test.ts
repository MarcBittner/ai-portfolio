import { test } from 'node:test';
import { App } from 'aws-cdk-lib';
import { Match, Template } from 'aws-cdk-lib/assertions';
import { Code } from 'aws-cdk-lib/aws-lambda';
import { DepositStack } from './stack.ts';

test('failed events are redelivered alone, then parked and alarmed', () => {
  const template = Template.fromStack(new DepositStack(new App(), 'Test', { code: Code.fromInline('//') }));
  template.hasResourceProperties('AWS::Lambda::EventSourceMapping', { FunctionResponseTypes: ['ReportBatchItemFailures'] });
  template.hasResourceProperties('AWS::SQS::Queue', { RedrivePolicy: Match.objectLike({ maxReceiveCount: 5 }) });
  template.resourceCountIs('AWS::CloudWatch::Alarm', 1);
});
