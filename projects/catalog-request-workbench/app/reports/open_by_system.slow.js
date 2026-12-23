var report = {};
var request = new GlideRecord('sc_req_item');
request.query();
while (request.next()) {
    if (request.state == 'awaiting_approval') {
        var system = new GlideRecord('u_mission_system');
        system.get(request.system);
        var name = system.getValue('name');
        report[name] = (report[name] || 0) + 1;
    }
}
result = report;
