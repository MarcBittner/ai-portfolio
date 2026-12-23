if (gs.hasRole('itil') || current.requested_for == gs.getUserID()) {
    answer = true;
} else {
    var approval = new GlideRecord('sysapproval_approver');
    approval.addQuery('request', current.getUniqueValue());
    approval.addQuery('approver', gs.getUserID());
    approval.setLimit(1);
    approval.query();
    answer = approval.hasNext();
}
