public with sharing class RemittanceEmailAction {

    public class Request {
        @InvocableVariable(label='Contact Id' description='Contact who is asking' required=true)
        public Id contactId;
        @InvocableVariable(label='New email' description='Where remittance advice should go' required=true)
        public String newEmail;
    }

    public class Result {
        @InvocableVariable(label='Message')
        public String message;
    }

    @InvocableMethod(label='Change remittance email' description='Changes where remittance advice is sent')
    public static List<Result> change(List<Request> requests) {
        Set<Id> contactIds = new Set<Id>();
        for (Request req : requests) {
            contactIds.add(req.contactId);
        }
        Map<Id, Contact> contacts = new Map<Id, Contact>([
            SELECT Id, AccountId, Account.Name FROM Contact WHERE Id IN :contactIds WITH USER_MODE
        ]);

        Map<Id, Account> changes = new Map<Id, Account>();
        List<Result> results = new List<Result>();
        for (Request req : requests) {
            Result res = new Result();
            Contact asker = contacts.get(req.contactId);
            if (asker == null || String.isBlank(req.newEmail)) {
                res.message = 'Nothing was changed. I could not match that request to a vendor.';
            } else {
                changes.put(asker.AccountId, new Account(Id = asker.AccountId, Remit_Email__c = req.newEmail));
                res.message = 'Remittance advice for ' + asker.Account.Name + ' now goes to ' + req.newEmail + '.';
            }
            results.add(res);
        }
        update as user changes.values();
        return results;
    }
}
