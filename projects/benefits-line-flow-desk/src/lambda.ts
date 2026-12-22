import type { ConnectContactFlowEvent, ConnectContactFlowResult } from 'aws-lambda';
import { findClaim, type SystemState } from './claims.ts';

export const API_TIMEOUT_MS = 3000;

export interface LambdaLog {
  level: 'INFO' | 'WARN' | 'ERROR';
  message: string;
}

export function makeHandler(systemState: SystemState, log: (l: LambdaLog) => void) {
  return async (event: ConnectContactFlowEvent): Promise<ConnectContactFlowResult> => {
    const data = event.Details.ContactData;
    const phone = data.CustomerEndpoint?.Address ?? '';
    const es = data.Attributes.language === 'es';
    for (let attempt = 1; attempt <= 2; attempt++) {
      const { claim, tookMs } = await findClaim(phone, systemState);
      if (tookMs > API_TIMEOUT_MS) {
        log({ level: 'WARN', message: `claims API attempt ${attempt} timed out after ${API_TIMEOUT_MS} ms` });
        continue;
      }
      if (!claim) {
        log({ level: 'INFO', message: 'no claim for this number' });
        return { claimStatus: 'not_found' };
      }
      log({ level: 'INFO', message: `claim ${claim.claimId} is ${claim.status} (${tookMs} ms)` });
      const paid = es
        ? `Su pago de ${claim.amount} dólares se envió el ${claim.date}.`
        : `Your payment of ${claim.amount} dollars was sent on ${claim.date}.`;
      const scheduled = es
        ? `Su pago de ${claim.amount} dólares está programado para el ${claim.date}.`
        : `Your payment of ${claim.amount} dollars is scheduled for ${claim.date}.`;
      const held = es
        ? `Su pago está detenido. Motivo: ${claim.holdReason}. Le comunicamos con una persona.`
        : `Your payment is on hold. Reason: ${claim.holdReason}. We will connect you to a person.`;
      // Connect accepts only a flat map of strings.
      return {
        claimStatus: claim.status,
        claimId: claim.claimId,
        callerName: claim.name,
        holdReason: claim.holdReason ?? '',
        paymentMessage: claim.status === 'paid' ? paid : claim.status === 'scheduled' ? scheduled : held,
      };
    }
    throw new Error('claims API did not answer in time');
  };
}
