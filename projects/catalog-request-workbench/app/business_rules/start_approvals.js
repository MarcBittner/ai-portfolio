(function executeRule(current, previous) {
    var approvers = new AccessRules().approversFor(current);
    for (var i = 0; i < approvers.length; i++) {
        var approval = new GlideRecord('sysapproval_approver');
        approval.initialize();
        approval.request = current.getUniqueValue();
        approval.approver = approvers[i];
        approval.sequence = i + 1;
        approval.state = i === 0 ? 'requested' : 'not_yet_requested';
        approval.insert();
    }
})(current, previous);
