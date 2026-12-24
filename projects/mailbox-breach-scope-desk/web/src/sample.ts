// An invented case in the shape of a Purview audit export and a content-search list. All addresses are documentation addresses.
import { quote } from './csv';

const USER = 'j.alvarado@harborcare.example';
const LAPTOP = 'a1f0c2d4-0b1e-4c55-9a01-5d2f3c7e1001';
const PHONE = 'a1f0c2d4-0b1e-4c55-9a01-5d2f3c7e2002';
const S = { laptop: '7c1e-laptop', phone: '52ab-phone', thief: 'e90d-new', travel: '31f7-travel' };
const IP = { office: '203.0.113.24', phone: '198.51.100.77', thief: '192.0.2.140', replay: '192.0.2.155', hotel: '198.51.100.201' };

export const SAMPLE_SINCE = '2026-12-09T17:42';
export const SAMPLE_DISCOVERED = '2026-12-14T09:20';
export const SAMPLE_CONTRACTS = 'Bayline Health Plan, 24 hours\nMesa Community Plan, 5 days\n';

type M = [id: string, folder: string, received: string, subject: string, heldFor: string, people: string, data: string, locked?: string, passwordIn?: string];
const mail: M[] = [
  ['case-nov', 'Inbox/Caseload', '2026-11-30 16:05', 'Caseload export November', '', 'H1001..H1180', 'name; dob; diagnosis'],
  ['case-dec', 'Inbox/Caseload', '2026-12-07 16:04', 'Caseload export December', '', 'H1001..H1212', 'name; dob; diagnosis'],
  ['refer-lock', 'Inbox', '2026-12-08 19:12', 'Clinic transfer list (locked file)', '', 'H2001..H2140', 'name; dob; diagnosis; insurance', 'yes', 'refer-pass'],
  ['refer-pass', 'Inbox', '2026-12-08 19:15', 'Password for the file I just sent', '', '', ''],
  ['audit-lock', 'Inbox', '2026-12-03 21:40', 'Chart audit sample (locked file)', '', 'H2201..H2260', 'name; dob; diagnosis', 'yes', ''],
  ['visit-1', 'Inbox', '2026-12-09 15:20', 'Missed visit, please call back', '', 'H3001; H1007', 'name; medical'],
  ['visit-2', 'Inbox', '2026-12-08 22:31', 'Housing letters to sign', '', 'H3002; H3003; H3004; H3005', 'name; medical'],
  ['visit-3', 'Inbox', '2026-12-08 17:02', 'Crisis line follow-up', '', 'H3006; H3007; H3008', 'name; diagnosis'],
  ['visit-4', 'Inbox', '2026-12-07 18:44', 'Medication questions', '', 'H3009; H3010; H3011', 'name; medication'],
  ['visit-5', 'Sent Items', '2026-12-09 16:10', 'Re: transport for Friday', '', 'H3012; H3013; H3014', 'name; medical'],
  ['ref-1', 'Inbox', '2026-12-10 18:30', 'New referrals for this week', 'Bayline Health Plan', 'B4001..B4041', 'name; dob; insurance; diagnosis'],
  ['ref-2', 'Inbox', '2026-12-11 18:32', 'Referral corrections', 'Bayline Health Plan', 'B4036..B4059', 'name; dob; insurance'],
  ['ref-3', 'Inbox', '2026-12-12 01:12', 'Urgent referral', 'Bayline Health Plan', 'B4060..B4065', 'name; dob; diagnosis'],
  ['enroll', 'Inbox/Admin', '2026-11-18 20:00', 'Enrollment roster, autumn', '', 'H5001..H5224', 'name; dob; medical'],
  ['mesa', 'Inbox/Admin', '2026-11-24 17:25', 'Quarterly outreach list', 'Mesa Community Plan', 'P6001..P6038', 'name; dob; insurance'],
  ['staff', 'Inbox', '2026-12-09 14:00', 'Holiday rota', '', '', ''],
  ['news', 'Inbox', '2026-12-13 15:00', 'Building closed on Friday', '', '', ''],
  ['late', 'Inbox', '2026-12-13 19:30', 'Lab results to file', '', 'H7001..H7003', 'name; medical'],
];
export const SAMPLE_MAIL =
  ['message_id,folder,received,subject,held_for,people,data,locked,password_in',
    ...mail.map((m) => [`<${m[0]}@harborcare.example>`, ...m.slice(1, 7), m[7] ?? 'no', m[8] ? `<${m[8]}@harborcare.example>` : ''].map((c) => quote(c!)).join(',')),
  ].join('\n') + '\n';

let n = 0;
function row(time: string, op: string, ip: string, session: string, more: object, workload = 'Exchange') {
  const CreationTime = `2026-${time}`;
  const Id = `00000000-0000-4000-8000-${String(++n).padStart(12, '0')}`;
  const data = { CreationTime, Id, Operation: op, UserId: USER, Workload: workload, ...(workload === 'Exchange' ? { ClientIPAddress: ip, SessionId: session } : { ClientIP: ip }), ...more };
  return [Id, `${CreationTime}Z`, op, USER, quote(JSON.stringify(data))].join(',');
}
const props = (o: Record<string, string>) => Object.entries(o).map(([Name, Value]) => ({ Name, Value }));
const signin = (t: string, ip: string, s: string, device: string, os: string) =>
  row(t, 'UserLoggedIn', ip, s, { DeviceProperties: props({ ...(device ? { Id: device } : {}), OS: os, SessionId: s }) }, 'AzureActiveDirectory');
const bind = (t: string, ip: string, s: string, client: string, folder: string, ids: string[], throttled = false) =>
  row(t, 'MailItemsAccessed', ip, s, {
    ClientInfoString: client, OperationCount: ids.length, OperationProperties: props({ MailAccessType: 'Bind', IsThrottled: throttled ? 'True' : 'False' }),
    Folders: [{ Path: `\\${folder}`, FolderItems: ids.map((i) => ({ InternetMessageId: `<${i}@harborcare.example>` })) }],
  });
const sync = (t: string, ip: string, s: string, client: string, folder: string) =>
  row(t, 'MailItemsAccessed', ip, s, {
    ClientInfoString: client, OperationProperties: props({ MailAccessType: 'Sync', IsThrottled: 'False' }),
    Item: { ParentFolder: { Path: `\\${folder}`, Name: folder.split('\\').pop() } },
  });
const OUTLOOK = 'Client=MSExchangeRPC; Outlook 16';
const WEB = 'Client=OWA; Mozilla/5.0';
const REST = 'Client=REST; script';

const rows = [
  signin('12-01T16:01:12', IP.office, S.laptop, LAPTOP, 'Windows 11'),
  sync('12-01T16:02:40', IP.office, S.laptop, OUTLOOK, 'Inbox'),
  signin('12-02T01:20:03', IP.phone, S.phone, PHONE, 'iOS 19'),
  sync('12-07T16:10:00', IP.office, S.laptop, OUTLOOK, 'Inbox\\Caseload'),
  bind('12-09T16:12:09', IP.office, S.laptop, OUTLOOK, 'Inbox', ['visit-1', 'staff']),
  signin('12-09T17:46:31', IP.thief, S.thief, '', 'Linux'),
  bind('12-09T17:49:02', IP.thief, S.thief, WEB, 'Inbox', ['visit-1', 'visit-2', 'visit-3', 'visit-4']),
  bind('12-09T17:53:44', IP.thief, S.thief, WEB, 'Inbox', ['refer-lock', 'audit-lock']),
  bind('12-09T17:55:10', IP.thief, S.thief, WEB, 'Inbox', ['refer-pass']),
  bind('12-09T17:58:27', IP.thief, S.thief, WEB, 'Sent Items', ['visit-5']),
  row('12-09T18:02:15', 'New-InboxRule', IP.thief, S.thief, { Parameters: props({ Name: '.', SubjectContainsWords: 'referral', ForwardTo: 'smtp:intake-desk@mailbox.example', MarkAsRead: 'True' }) }),
  bind('12-09T21:05:00', IP.office, S.laptop, OUTLOOK, 'Inbox', ['refer-lock', 'refer-pass']),
  sync('12-10T02:13:50', IP.replay, S.laptop, OUTLOOK, 'Inbox\\Caseload'),
  bind('12-11T03:05:33', IP.thief, S.thief, REST, 'Inbox', ['visit-3', 'visit-4', 'staff'], true),
  signin('12-12T03:30:20', IP.hotel, S.travel, LAPTOP, 'Windows 11'),
  bind('12-12T03:34:05', IP.hotel, S.travel, OUTLOOK, 'Inbox', ['ref-3']),
  bind('12-14T16:20:41', IP.office, S.laptop, OUTLOOK, 'Inbox', ['late']),
  row('12-14T17:31:00', 'Remove-InboxRule', IP.office, S.laptop, { Parameters: props({ Identity: `${USER}\\.` }) }),
];
export const SAMPLE_LOG = ['RecordId,CreationDate,Operations,UserIds,AuditData', ...rows].join('\n') + '\n';
