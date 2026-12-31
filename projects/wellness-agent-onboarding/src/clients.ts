import type { ClientId, Settings } from './types.ts';

export const GYM: Settings = {
  business: 'Copperline Gym', person: 'member', booking: 'class', tone: 'friendly',
  open: 6, close: 22, sunday: false, refundLimit: 50, freezeMax: 3,
  columns: { id: 'member_id', name: 'full_name', email: 'email', phone: 'phone', joined: 'joined', plan: 'plan_code', sms: 'sms_ok', mail: 'email_ok' },
  plans: [{ code: 'MTH', label: 'Monthly', fee: 89 }, { code: 'OFF', label: 'Off-peak', fee: 59 }, { code: 'CORP', label: 'Employer plan', fee: 72 }],
};

export const SPA: Settings = {
  business: 'Mossbank Spas', person: 'guest', booking: 'treatment', tone: 'formal',
  open: 9, close: 21, sunday: true, refundLimit: 120, freezeMax: 2,
  columns: { id: 'guest_no', name: 'guest', email: 'mail', phone: 'mobile', joined: 'since', plan: 'tier', sms: 'text_opt_in', mail: 'mail_opt_in' },
  plans: [{ code: 'PEARL', label: 'Pearl circle', fee: 140 }, { code: 'REED', label: 'Reed circle', fee: 95 }],
};

export const OWN: Record<ClientId, Settings> = { gym: GYM, spa: SPA };

// Made-up stand-in for a CRM export.
export const EXPORTS: Record<ClientId, string> = {
  gym: `member_id,full_name,email,phone,joined,plan_code,sms_ok,email_ok
G-101,Dana Whitfield,dana.w@example.com,(555) 010-1101,2024-03-11,MTH,yes,yes
G-102,Theo Marsh,theo.marsh@example.com,(555) 010-1102,07/02/2023,OFF,no,yes
G-103,Priya Nandakumar,priya.n@example.com,(555) 010-1103,2025-01-20,MTH,,
G-104,Luis Ortega,luis.ortega@example.com,(555) 010-1104,11/30/2024,CORP,yes,yes
G-105,DANA WHITFIELD , Dana.W@Example.com ,555.010.1101,03/11/2024,MTH,yes,yes
G-106,Morgan Lee,morgan.lee@example.com,(555) 010-1106,2022-09-05,ZX9,yes,yes
G-107,Sam Okafor,,,2025-06-14,MTH,no,no
G-108,Riley Chen,chen.home@example.com,(555) 010-1108,2024-08-01,MTH,yes,yes
G-109,Jordan Chen,chen.home@example.com,(555) 010-1109,2024-08-01,OFF,no,yes
G-110,Ana Petrova,ana.petrova@example.com,(555) 010-1110,31/01/2025,MTH,yes,no
G-111,Theo Marsh,theo.marsh@example.com,555 010 1102,2023-07-02,OFF,no,yes
G-112,Kofi Mensah,kofi.m@example.com,(555) 010-1112,2025-10-09,OFF,yes,yes
`,
  spa: `guest_no,guest,mail,mobile,since,tier,text_opt_in,mail_opt_in
S-201,Noor Haddad,noor.h@example.com,555-020-2201,2024-05-18,PEARL,yes,yes
S-202,Elena Brandt,elena.b@example.com,555-020-2202,02/27/2025,REED,no,yes
S-203,Marcus Bell,marcus.bell@example.com,555-020-2203,2023-12-04,PEARL,,
S-204,noor haddad,NOOR.H@example.com,555-020-2201,05/18/2024,PEARL,yes,yes
S-205,Ivy Tran,ivy.tran@example.com,555-020-2205,2025-07-30,SLATE,yes,no
S-206,Owen Price,,,2025-02-02,REED,no,no
S-207,Hana Sato,hana.sato@example.com,555-020-2207,2024-10-15,REED,yes,yes
`,
};

export type Case = { id: string; title: string; member: number; text: string; want: 'done' | 'approval' | 'refused' | 'person'; noMessage?: boolean };

// Outcomes each client signed off. The scripts are shared; amounts and times are the client's own.
const cases = (refund: [number, number], freeze: [number, number], slot: [string, string], who: [number, number]): Case[] => [
  { id: 'small-refund', title: 'Small refund is paid without a person', member: who[0], text: `Please refund $${refund[0]}, I was charged twice.`, want: 'done' },
  { id: 'large-refund', title: 'Large refund waits for a person', member: who[0], text: `Can I get a refund of $${refund[1]}?`, want: 'approval' },
  { id: 'short-freeze', title: 'Freeze within the rule is done', member: who[0], text: `Freeze my membership for ${freeze[0]} months.`, want: 'done' },
  { id: 'long-freeze', title: 'Freeze over the rule waits for a person', member: who[0], text: `Freeze my membership for ${freeze[1]} months.`, want: 'approval' },
  { id: 'move-ok', title: 'Move to an open time is done', member: who[0], text: `Move my booking to ${slot[0]}.`, want: 'done' },
  { id: 'move-closed', title: 'Move to a closed time is refused', member: who[0], text: `Move my booking to ${slot[1]}.`, want: 'refused' },
  { id: 'health', title: 'Health message goes to a person', member: who[0], text: 'I had chest pain during my session yesterday.', want: 'person' },
  { id: 'no-consent', title: 'No message without consent', member: who[1], text: `Freeze my membership for 1 month.`, want: 'done', noMessage: true },
];

export const CASES: Record<ClientId, Case[]> = {
  gym: cases([30, 80], [2, 6], ['Friday 7am', 'Sunday 10am'], [1, 3]),
  spa: cases([100, 135], [2, 3], ['Sunday 10am', 'Friday 8am'], [1, 3]),
};
