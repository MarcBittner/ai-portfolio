(function executeRule(current, previous) {
    var request = new GlideRecord('sc_req_item');
    request.get(current.request);

    if (current.state == 'rejected') {
        request.state = 'rejected';
        request.update();
        return;
    }

    var next = new GlideRecord('sysapproval_approver');
    next.addQuery('request', current.request);
    next.addQuery('state', 'not_yet_requested');
    next.orderBy('sequence');
    next.setLimit(1);
    next.query();
    if (next.next()) {
        next.state = 'requested';
        next.update();
    } else {
        request.state = 'fulfilling';
        request.update();
    }
})(current, previous);
