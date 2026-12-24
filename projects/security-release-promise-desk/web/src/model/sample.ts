export const SAMPLE = {
  people: `person,team,writes,approves,on call weeks,away
Secrets lead,Secrets,secrets api;crypto,secrets api;crypto;rotation,2027-02-15,
Secrets senior 1,Secrets,secrets api;rotation;crypto,secrets api;rotation,2027-01-11;2027-02-22,
Secrets senior 2,Secrets,secrets api;pki;console,secrets api;console,2027-02-01,
Secrets engineer 1,Secrets,rotation;kubernetes,rotation;kubernetes,2027-01-25,
Secrets engineer 2,Secrets,kubernetes;secrets api,kubernetes,2027-01-18,
Secrets engineer 3,Secrets,console;rotation,console,2027-02-08,
Certs lead,Certs,pki;signing;enrolment,pki;signing;enrolment,2027-01-18;2027-02-22,
Certs senior,Certs,pki;enrolment,,2027-02-08,
Certs engineer 1,Certs,enrolment;pki,,2027-01-25,
Certs engineer 2,Certs,signing;enrolment,,2027-02-01,
Certs engineer 3,Certs,enrolment;console,console,2027-01-11;2027-02-15,2027-02-04..2027-02-05
`,
  work: `id,title,team,area,kind,owner,days left,approval days,service,after,customer,delivery,import days,promised for,date can move
SEC-41,Stop token replay in machine login,Secrets,secrets api,security,Secrets lead,3,1,secret reads,,Every self-hosted customer,self-hosted,,2027-01-29,no
PKI-18,Cross-sign the new root before the old one expires,Certs,pki,feature,Certs senior,5,2,cert issuing,,Regional bank,air-gapped,8,2027-02-10,no
SEC-37,Rotate database logins without a restart,Secrets,rotation,feature,Secrets engineer 1,6,1,secret reads,,Payments company,cloud,,2027-01-22,yes
PKI-22,Automatic renewal for factory devices,Certs,enrolment,feature,Certs engineer 1,6,2,cert issuing,,Chip maker,self-hosted,,2027-01-29,yes
SGN-09,Sign release files with a hardware key,Certs,signing,feature,Certs engineer 2,7,2,,,Medical device maker,cloud,,2027-01-29,yes
SEC-44,Per-folder encryption keys,Secrets,crypto,feature,Secrets senior 1,8,2,secret reads,,Public agency,air-gapped,5,2027-03-05,yes
K8S-12,Operator survives a full region outage,Secrets,kubernetes,reliability,Secrets engineer 2,5,1,,,AI model host,self-hosted,,2027-01-29,yes
SEC-46,Serve secrets from cache when the database is down,Secrets,secrets api,reliability,Secrets senior 2,6,2,secret reads,,,cloud,,,
PKI-25,Split the revocation list so it stays small,Certs,pki,reliability,Certs lead,5,1,cert issuing,,,cloud,,,
UI-30,New audit log screen,Secrets,console,feature,Secrets engineer 3,7,1,,,,cloud,,,
UI-31,Certificate search screen,Certs,console,feature,Certs engineer 3,6,1,,,,cloud,,,
DEV-07,Cut the test run from 40 to 12 minutes,Secrets,secrets api,velocity,Secrets senior 2,5,1,,,,cloud,,,
SGN-11,Signing for mobile app stores,Certs,signing,feature,Certs lead,6,1,,,,cloud,,,
`,
  rules: `rule,value,date,minutes
today,2027-01-11,,
self-hosted release,,2027-01-28,
self-hosted release,,2027-02-25,
self-hosted release,,2027-03-25,
holiday,,2027-01-18,
holiday,,2027-02-15,
soak days before a release,5,,
coaching days,3,,
handover days,1,,
least % for security and reliability,25,,
service: secret reads,99.99,,
service: cert issuing,99.95,,
outage: secret reads,,2026-12-29,2.5
outage: cert issuing,,2027-01-05,6
`,
};
