/**
 * @NApiVersion 2.1
 * @NScriptType UserEventScript
 */
define(['N/log'], (log) => {
  const WEST = ['AZ', 'CA', 'NV', 'OR', 'WA'];
  const RENO = 14;

  const beforeSubmit = (context) => {
    if (context.type !== context.UserEventType.CREATE) return;
    const order = context.newRecord;
    const state = order.getValue({ fieldId: 'shipstate' });
    if (WEST.includes(state)) {
      order.setValue({ fieldId: 'location', value: RENO });
      log.debug({ title: 'Routed west', details: order.getValue({ fieldId: 'tranid' }) });
    }
  };

  return { beforeSubmit };
});
