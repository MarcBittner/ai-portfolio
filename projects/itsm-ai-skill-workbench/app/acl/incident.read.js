// Read ACLs on incident fields. A field not listed is readable by everyone on the record.
var INCIDENT_READ_ACL = {
  work_notes: ['itil'],
  caller_phone: ['itil'],
  close_notes: ['itil'],
};
