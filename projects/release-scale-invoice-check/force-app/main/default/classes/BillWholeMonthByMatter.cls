public with sharing class BillWholeMonthByMatter implements Database.Batchable<SObject> {
    @AuraEnabled
    public static void run() {
        Database.executeBatch(new BillWholeMonthByMatter(), 50);
    }

    public Database.QueryLocator start(Database.BatchableContext context) {
        return Database.getQueryLocator([
            SELECT Id
            FROM Matter__c
            WHERE Id IN (SELECT Matter__c FROM Time_Entry__c WHERE Billed__c = false)
        ]);
    }

    public void execute(Database.BatchableContext context, List<Matter__c> matters) {
        List<Time_Entry__c> entries = [
            SELECT Matter__c, Hours__c, Rate__c, Matter__r.Discount_Percent__c
            FROM Time_Entry__c
            WHERE Matter__c IN :matters AND Billed__c = false
        ];
        insert draft(entries);
    }

    public void finish(Database.BatchableContext context) {
    }

    private static List<Invoice__c> draft(List<Time_Entry__c> entries) {
        Map<Id, Invoice__c> invoices = new Map<Id, Invoice__c>();
        for (Time_Entry__c e : entries) {
            Invoice__c bill = invoices.get(e.Matter__c);
            if (bill == null) {
                bill = new Invoice__c(Matter__c = e.Matter__c, Hours__c = 0, Amount__c = 0);
                bill.Discount_Percent__c = e.Matter__r.Discount_Percent__c;
                invoices.put(e.Matter__c, bill);
            }
            bill.Hours__c += e.Hours__c;
            bill.Amount__c += e.Hours__c * e.Rate__c;
        }
        for (Invoice__c bill : invoices.values()) {
            // The agreed percent off whatever a matter's month comes to above 10,000 dollars.
            Decimal over = Math.max(bill.Amount__c - 10000, 0);
            bill.Discount__c = (over * bill.Discount_Percent__c / 100).setScale(2, RoundingMode.HALF_UP);
            bill.Total__c = bill.Amount__c - bill.Discount__c;
        }
        return invoices.values();
    }
}
