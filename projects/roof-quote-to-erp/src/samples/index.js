import { readFileSync } from 'node:fs';

const read = (path) => readFileSync(new URL(path, import.meta.url), 'utf8');

export function samples() {
  return {
    delivered: read('./PartnerOrderHandler.cls'),
    reworked: read('../../force-app/main/default/classes/OrderSubmitHandler.cls'),
  };
}
