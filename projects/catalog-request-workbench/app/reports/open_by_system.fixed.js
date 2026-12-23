var names = {};
var system = new GlideRecord('u_mission_system');
system.query();
while (system.next()) {
    names[system.getUniqueValue()] = system.getValue('name');
}

var report = {};
var open = new GlideAggregate('sc_req_item');
open.addQuery('state', 'awaiting_approval');
open.addAggregate('COUNT');
open.groupBy('system');
open.query();
while (open.next()) {
    report[names[open.getValue('system')]] = Number(open.getAggregate('COUNT'));
}
result = report;
