public with sharing class CaseQueueController {
    @AuraEnabled(cacheable=true)
    public static List<Case> openCases() {
        return [SELECT Id, CaseNumber, Subject, Status FROM Case WHERE IsClosed = false WITH USER_MODE];
    }
}
