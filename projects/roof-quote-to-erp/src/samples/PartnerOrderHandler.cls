public class PartnerOrderHandler {
    public static void afterUpdate(List<Order> orders) {
        for (Order o : orders) {
            if (o.Status == 'Activated') {
                Account a = [SELECT Id, Name, ERP_System__c FROM Account WHERE Id = :o.AccountId];
                o = new Order(Id = o.Id, ERP_Status__c = 'Sending');
                if (a.ERP_System__c == 'SAP') {
                    o.OwnerId = '005Hs00000AbCdE';
                }
                update o;
                try {
                    HttpRequest req = new HttpRequest();
                    req.setEndpoint('callout:ERP/orders');
                    req.setMethod('POST');
                    req.setBody(JSON.serialize(o));
                    new Http().send(req);
                } catch (Exception e) {
                }
            }
        }
    }
}
