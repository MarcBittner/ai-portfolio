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
        var user = new GlideRecord('sys_user');
        user.get(request.requested_for);
        var contractEnd = user.getValue('contract_end');
        if (contractEnd && String(request.end_date) > contractEnd) {
            problems.push('Access cannot end after the contract ends (' + contractEnd + ').');
        }
        return problems;
    },

    approversFor: function (request) {
        var user = new GlideRecord('sys_user');
        user.get(request.requested_for);
        var system = new GlideRecord('u_mission_system');
        system.get(request.system);
        var approvers = [user.getValue('manager'), system.getValue('owner')];
        if (request.access_level == 'privileged') {
            var officer = new GlideRecord('sys_user');
            officer.addQuery('role', 'security_officer');
            officer.setLimit(1);
            officer.query();
            if (officer.next()) {
                approvers.push(officer.getUniqueValue());
            }
        }
        return approvers;
    },

    type: 'AccessRules'
};
