(function runActivity(current) {
    var grant = new GlideRecord('u_access_grant');
    grant.addQuery('correlation_id', current.number);
    grant.setLimit(1);
    grant.query();
    if (grant.next()) {
        current.state = 'closed_complete';
        current.update();
        return;
    }

    var message = new sn_ws.RESTMessageV2('Identity Service', 'create_entitlement');
    message.setStringParameterNoEscape('correlation_id', current.getValue('number'));
    message.setStringParameterNoEscape('user', current.getValue('requested_for'));
    message.setStringParameterNoEscape('system', current.getValue('system'));
    message.setStringParameterNoEscape('level', current.getValue('access_level'));
    var status = message.execute().getStatusCode();

    if (status === 201 || status === 200) {
        grant.initialize();
        grant.correlation_id = current.number;
        grant.user = current.requested_for;
        grant.system = current.system;
        grant.level = current.access_level;
        grant.end_date = current.end_date;
        grant.insert();
        current.state = 'closed_complete';
        current.update();
        return;
    }

    current.state = 'fulfilment_failed';
    current.update();
    var incident = new GlideRecord('incident');
    incident.addQuery('correlation_id', current.number);
    incident.setLimit(1);
    incident.query();
    if (!incident.next()) {
        incident.initialize();
        incident.correlation_id = current.number;
        incident.short_description = 'Access not created for ' + current.number + ': identity service returned ' + status;
        incident.assignment_group = 'Identity operations';
        incident.insert();
    }
})(current);
