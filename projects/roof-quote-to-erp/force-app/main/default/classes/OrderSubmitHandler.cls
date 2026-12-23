public with sharing class OrderSubmitHandler {
    public static void afterUpdate(List<Order> orders, Map<Id, Order> oldOrders) {
        Set<Id> accountIds = new Set<Id>();
        List<Order> submitted = new List<Order>();
        for (Order o : orders) {
            if (o.Status == 'Activated' && oldOrders.get(o.Id).Status != 'Activated') {
                submitted.add(o);
                accountIds.add(o.AccountId);
            }
        }
        if (submitted.isEmpty()) {
            return;
        }
        Map<Id, Account> accounts = new Map<Id, Account>(
            [SELECT Id, ERP_System__c FROM Account WHERE Id IN :accountIds WITH USER_MODE]
        );
        List<Order_Submitted__e> events = new List<Order_Submitted__e>();
        List<Order> changes = new List<Order>();
        for (Order o : submitted) {
            events.add(new Order_Submitted__e(
                Order_Key__c = o.Id,
                Erp_System__c = accounts.get(o.AccountId).ERP_System__c
            ));
            changes.add(new Order(Id = o.Id, ERP_Status__c = 'Sending'));
        }
        update as user changes;
        for (Database.SaveResult result : EventBus.publish(events)) {
            if (!result.isSuccess()) {
                throw new OrderPublishException(result.getErrors()[0].getMessage());
            }
        }
    }

    public class OrderPublishException extends Exception {}
}
