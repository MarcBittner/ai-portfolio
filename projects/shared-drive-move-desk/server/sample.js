'use strict';

const domain = 'harbor.example';
const g = (name, level) => ({ email: `${name}@${domain}`, level });

const siteGrants = [g('it-admins', 'Full Control'), g('claims-staff', 'Edit'), g('field-adjusters', 'Contribute'), g('claims-readers', 'Read')];

const items = [];
function folder(id, parent, name, grants) {
  items.push({ id, type: 'folder', parent, name, path: pathOf(parent, name), grants: grants || null });
}
function file(id, parent, name, size, extra) {
  items.push({ id, type: 'file', parent, name, path: pathOf(parent, name), size, ...extra });
}
function pathOf(parent, name) {
  const p = items.find((i) => i.id === parent);
  return `${p ? p.path : ''}/${name}`;
}

folder('f-claims', null, 'Open claims');
file('d-01', 'f-claims', 'claim-register.xlsx', 48213, { editedDuringCopy: true });
file('d-02', 'f-claims', 'intake-checklist.docx', 17880);
file('d-03', 'f-claims', 'adjuster-handbook.pdf', 301554, { throttled: true });
file('d-04', 'f-claims', 'Home.aspx', 9120);
folder('f-hr', null, 'Staff cases', [g('it-admins', 'Full Control'), g('hr-leads', 'Edit')]);
file('d-05', 'f-hr', 'case-2026-014.docx', 22140);
file('d-06', 'f-hr', 'leave-log.xlsx', 13002, { checkedOut: true });
folder('f-vendor', null, 'Vendor contracts', [...siteGrants, { email: 'counsel@outside-firm.example', level: 'Contribute' }]);
file('d-07', 'f-vendor', 'towing-agreement.pdf', 188340, { lostReply: true });
file('d-08', 'f-vendor', 'glass-repair-agreement.pdf', 175002);
folder('f-fin', null, 'Settlement approvals', [g('it-admins', 'Full Control'), g('finance-team', 'Edit'), g('claims-staff', 'Read')]);
file('d-09', 'f-fin', 'approval-matrix.xlsx', 10980);
file('d-10', 'f-fin', 'q4-settlements.xlsx', 66210);
folder('f-train', null, 'Training');
file('d-11', 'f-train', 'new-starter-guide.docx', 40110);
file('d-12', 'f-train', 'walkthrough.mp4', 910220);
file('d-13', 'f-train', 'team-notes.onetoc2', 2200);

const inventory = { site: { name: 'Claims Operations', domain, grants: siteGrants }, items };
/* Has no Google group yet, so sharing with it fails the way a stale SharePoint group does. */
const missingGroups = [`claims-readers@${domain}`];

const parityCases = [
  { name: 'Small order', input: { vendor: 'Northgate Supply', amount: 240, neededBy: '2027-01-20' }, expect: { ok: true, approver: 'team-lead', rush: false } },
  { name: 'Exactly $1,000 stays with the team lead', input: { vendor: 'Northgate Supply', amount: 1000, neededBy: '2027-01-20' }, expect: { ok: true, approver: 'team-lead', rush: false } },
  { name: '$1,000.01 goes to the department head', input: { vendor: 'Northgate Supply', amount: 1000.01, neededBy: '2027-01-20' }, expect: { ok: true, approver: 'department-head', rush: false } },
  { name: 'Large order needs a reason', input: { vendor: 'Field Fleet Co', amount: 7200, neededBy: '2027-01-20' }, expect: { ok: false } },
  { name: 'Large order with a reason', input: { vendor: 'Field Fleet Co', amount: 7200, reason: 'Two replacement vans', neededBy: '2027-01-20' }, expect: { ok: true, approver: 'finance-director', rush: false } },
  { name: 'Nobody approves their own request', input: { vendor: 'Desk Depot', amount: 1500, neededBy: '2027-01-20', requesterRole: 'department-head' }, expect: { ok: true, approver: 'finance-director', rush: false } },
  { name: 'Due in two days is a rush', input: { vendor: 'Desk Depot', amount: 90, neededBy: '2027-01-07' }, expect: { ok: true, approver: 'team-lead', rush: true } },
];

const powerFx = [
  { control: 'btnSubmit.OnSelect', rule: 'If(IsBlank(txtVendor.Text) || Value(txtAmount.Text) <= 0 || (Value(txtAmount.Text) > 2000 && IsBlank(txtReason.Text)),\n   Notify("Check the form", NotificationType.Error))', fn: 'validateRequest_' },
  { control: 'lblApprover.Text', rule: 'If(Value(txtAmount.Text) > 5000, "finance-director",\n   Value(txtAmount.Text) > 1000, "department-head", "team-lead")\n// plus: skip a level when the requester is that approver', fn: 'approverFor_' },
  { control: 'icoRush.Visible', rule: 'DateDiff(Today(), dtpNeeded.SelectedDate, TimeUnit.Days) < 3', fn: 'isRush_' },
  { control: 'Patch + SendEmailV2', rule: 'Patch(Requests, Defaults(Requests), {Vendor: txtVendor.Text, Amount: Value(txtAmount.Text), Status: "Waiting"});\nOffice365Outlook.SendEmailV2(varApprover, "New request", txtReason.Text)', fn: 'submitRequest' },
];

module.exports = { inventory, missingGroups, parityCases, powerFx, domain };
