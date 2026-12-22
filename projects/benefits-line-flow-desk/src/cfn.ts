import { LABELS, LAMBDA_ARN, type Flow } from './flow.ts';

/** CloudFormation for one environment, so dev, test and production get the same flow. */
export function template(flow: Flow, version: number) {
  const content = JSON.stringify(flow).replaceAll(LAMBDA_ARN, '${ClaimLookupArn}');
  return {
    AWSTemplateFormatVersion: '2010-09-09',
    Description: `Benefits phone line contact flow, version ${version} (${flow.Actions.length} blocks: ${flow.Actions.map((a) => LABELS[a.Identifier]).join('; ')})`.slice(0, 1024),
    Parameters: {
      Stage: { Type: 'String', AllowedValues: ['dev', 'test', 'prod'] },
      ConnectInstanceArn: { Type: 'String' },
      ClaimLookupArn: { Type: 'String' },
    },
    Resources: {
      BenefitsLineFlow: {
        Type: 'AWS::Connect::ContactFlow',
        Properties: {
          InstanceArn: { Ref: 'ConnectInstanceArn' },
          Name: { 'Fn::Sub': 'benefits-line-${Stage}' },
          Type: 'CONTACT_FLOW',
          Content: { 'Fn::Sub': content },
        },
      },
      AllowConnectToInvoke: {
        Type: 'AWS::Connect::IntegrationAssociation',
        Properties: {
          InstanceId: { Ref: 'ConnectInstanceArn' },
          IntegrationType: 'LAMBDA_FUNCTION',
          IntegrationArn: { Ref: 'ClaimLookupArn' },
        },
      },
    },
  };
}
