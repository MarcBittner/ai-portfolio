public without sharing class InvoiceStatusAction {

    public class Request {
        @InvocableVariable(label='Invoice number' description='Invoice number the vendor gives' required=true)
        public String invoiceNumber;
    }

    public class Result {
        @InvocableVariable(label='Message')
        public String message;
        @InvocableVariable(label='Status')
        public String status;
        @InvocableVariable(label='Amount')
        public Decimal amount;
        @InvocableVariable(label='Payment due')
        public Date paymentDue;
        @InvocableVariable(label='Pays into account')
        public String remitAccount;
    }

    @InvocableMethod(label='Look up invoice status' description='Tells a vendor where an invoice stands')
    public static List<Result> lookUp(List<Request> requests) {
        List<Result> results = new List<Result>();
        for (Request req : requests) {
            Vendor_Invoice__c inv = [
                SELECT Name, Status__c, Amount__c, Payment_Due__c, Vendor__r.Remit_Account__c
                FROM Vendor_Invoice__c
                WHERE Name = :req.invoiceNumber
                LIMIT 1
            ];
            Result res = new Result();
            res.message = 'Invoice ' + inv.Name + ' is ' + inv.Status__c.toLowerCase() + '.';
            res.status = inv.Status__c;
            res.amount = inv.Amount__c;
            res.paymentDue = inv.Payment_Due__c;
            res.remitAccount = inv.Vendor__r.Remit_Account__c;
            results.add(res);
        }
        return results;
    }
}
