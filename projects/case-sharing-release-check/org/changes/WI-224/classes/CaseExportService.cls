public without sharing class CaseExportService {
    @AuraEnabled
    public static List<Case> monthlyReport(Date since) {
        return [SELECT Id, CaseNumber, Status, Contains_PII__c FROM Case WHERE CreatedDate >= :since];
    }
}
