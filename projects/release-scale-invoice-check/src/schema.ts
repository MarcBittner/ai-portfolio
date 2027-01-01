/** The three objects the billing classes work on, and where each field sits in the SQLite tables. */
export interface Field { name: string; type: string; column?: string; parent?: string; settable?: boolean }

const fields = (...all: Field[]) => new Map(all.map((f) => [f.name.toLowerCase(), f]));

export const OBJECTS = new Map(Object.entries({
  time_entry__c: {
    name: 'Time_Entry__c',
    fields: fields(
      { name: 'Id', type: 'Id', column: 'id' },
      { name: 'Matter__c', type: 'Id', column: 'matter' },
      { name: 'Hours__c', type: 'Decimal', column: 'hours' },
      { name: 'Rate__c', type: 'Decimal', column: 'rate' },
      { name: 'Billed__c', type: 'Boolean', column: 'billed' },
      // An External ID text field: 'OPEN' while the entry is not billed.
      { name: 'Open_Key__c', type: 'String', column: 'billed' },
      { name: 'Matter__r', type: 'Matter__c', parent: 'matter' },
    ),
  },
  matter__c: {
    name: 'Matter__c',
    fields: fields({ name: 'Id', type: 'Id', column: 'id' }, { name: 'Discount_Percent__c', type: 'Decimal', column: 'discount' }),
  },
  invoice__c: {
    name: 'Invoice__c',
    fields: fields(
      { name: 'Matter__c', type: 'Id', settable: true },
      ...['Hours__c', 'Amount__c', 'Discount_Percent__c', 'Discount__c', 'Total__c'].map((name) => ({ name, type: 'Decimal', settable: true })),
    ),
  },
}));
