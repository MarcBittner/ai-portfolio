var request = new GlideRecord('sc_req_item');
request.get(current.request);
answer = current.state == 'requested' &&
    current.approver == gs.getUserID() &&
    request.requested_for != gs.getUserID();
