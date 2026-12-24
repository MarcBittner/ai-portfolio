public with sharing class InvoiceSearchAction {

    public class Request {
        @InvocableVariable(label='Verified customer' description='Contact Id set by the verification topic' required=true)
        public Id verifiedCustomerId;
        @InvocableVariable(label='Search text' description='Part of an invoice number' required=true)
        public String searchText;
    }

    public class Result {
        @InvocableVariable(label='Matches')
        public String matches;
    }

    @InvocableMethod(label='Find invoices' description='Finds the invoices of the vendor by part of the number')
    public static List<Result> find(List<Request> requests) {
        Set<Id> contactIds = new Set<Id>();
        for (Request req : requests) {
            contactIds.add(req.verifiedCustomerId);
        }
        Map<Id, Contact> contacts = new Map<Id, Contact>([
            SELECT Id, AccountId FROM Contact WHERE Id IN :contactIds WITH USER_MODE
        ]);

        List<Result> results = new List<Result>();
        Map<String, String> answers = new Map<String, String>();
        for (Request req : requests) {
            Result res = new Result();
            res.matches = 'No invoice matches.';
            Contact asker = contacts.get(req.verifiedCustomerId);
            if (asker != null && String.isNotBlank(req.searchText)) {
                String key = asker.AccountId + '|' + req.searchText.toUpperCase();
                if (!answers.containsKey(key)) {
                    answers.put(key, search(asker.AccountId, req.searchText));
                }
                res.matches = answers.get(key);
            }
            results.add(res);
        }
        return results;
    }

    private static String search(Id vendorId, String text) {
        String soql = 'SELECT Name, Status__c FROM Vendor_Invoice__c'
            + ' WHERE (Vendor__c = :vendorId AND Name LIKE \'%' + text + '%\')'
            + ' ORDER BY Name LIMIT 20';
        List<String> lines = new List<String>();
        for (Vendor_Invoice__c inv : Database.query(soql, AccessLevel.USER_MODE)) {
            lines.add(inv.Name + ' (' + inv.Status__c + ')');
        }
        return lines.isEmpty() ? 'No invoice matches.' : String.join(lines, ', ');
    }
}
