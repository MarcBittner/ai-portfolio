// Script Include: approval routing and failure triage for the access request catalog item.
var AccessRequestPolicy = Class.create();
AccessRequestPolicy.prototype = {
  initialize: function () {},

  validate: function (request, system) {
    var errors = [];
    if (!/^[A-Z]{2}-\d{4}$/.test(request.staffId)) errors.push('Staff ID must look like RN-1042.');
    if (!system) errors.push('Choose a system.');
    else if (system.roles.indexOf(request.role) < 0) errors.push('That role does not exist on this system.');
    if (!request.reason || request.reason.length < 10) errors.push('Give a reason of at least 10 characters.');
    return errors;
  },

  // Patient data or an administrator role adds the security officer.
  approvals: function (request, system) {
    var needed = ['supervisor'];
    if (system.patientData || request.role === 'administrator') needed.push('security officer');
    return needed;
  },

  isRetryable: function (status) {
    return status === 0 || status === 429 || status >= 500;
  },

  likelyCause: function (status) {
    if (status === 0) return 'No answer from the target system: network path or service down.';
    if (status === 401 || status === 403) return 'Integration credential rejected: rotate or re-grant it.';
    if (status === 429) return 'Rate limit reached: slow the flow or raise the limit.';
    if (status >= 500) return 'Target system error or timeout: check its status, then replay.';
    return 'Request rejected: check the field mapping.';
  },

  type: 'AccessRequestPolicy'
};
