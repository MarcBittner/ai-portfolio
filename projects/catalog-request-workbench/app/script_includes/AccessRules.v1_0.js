var AccessRules = Class.create();
AccessRules.prototype = {
    initialize: function () {},

    validate: function (request) {
        var problems = [];
        if (String(request.justification).trim().length < 20) {
            problems.push('Justification must say why you need the access (20 characters or more).');
        }
        var open = new GlideRecord('sc_req_item');
        open.addQuery('requested_for', request.requested_for);
        open.addQuery('system', request.system);
        open.addQuery('state', 'IN', 'awaiting_approval,fulfilling,fulfilment_failed');
        open.setLimit(1);
        open.query();
        if (open.hasNext()) {
            problems.push('There is already an open request for this system.');
        }
        return problems;
    },

    approversFor: function (request) {
        var user = new GlideRecord('sys_user');
        user.get(request.requested_for);
        var system = new GlideRecord('u_mission_system');
        system.get(request.system);
        return [user.getValue('manager'), system.getValue('owner')];
    },

    type: 'AccessRules'
};
