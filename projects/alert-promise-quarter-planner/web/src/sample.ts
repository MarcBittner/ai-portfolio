import { readQuarter } from "./tables";
import type { Quarter } from "./plan";

/** Invented numbers. The same three tables a visitor can edit. */
export const SETTINGS = `setting,value
people of the largest customer,48000
people in a storm that hits several customers,110000
routine messages waiting at noon,300000
recipients looked up per second,200
texts per second,250
calls per second,40
push messages per second,2000
share with a mobile number,92
share with the app,35
share with a landline,25
second provider: texts per second,300
seconds until somebody switches by hand,900
seconds until the system switches,45
capacity left after losing a zone,50
contractor: weeks of work this quarter,10
contractor: cost this quarter,55
new hire: weeks of work this quarter,3
new hire: cost this quarter,45`;

export const WORK = `id,work,revenue,signed,backend,cloud,mobile,qa,cost,effect
REPLY,Two-way replies to alerts,420,yes,10,0,6,4,0,
SSO,Single sign-on for large customers,180,yes,6,3,0,2,0,
MAP,Draw an alert area on a map,310,no,9,0,4,3,0,
SAFE,"""I am safe"" button in the app",260,no,5,0,8,3,0,
REPORT,Delivery report export,90,no,6,0,0,2,0,
LOOK,New look for the dashboard,60,no,3,0,6,2,0,
LANE,Own lane for emergency alerts,0,no,5,2,0,2,0,lane=1
SECOND,Second text provider,0,no,5,1,0,2,20,second=1
WATCH,Automatic switch when a provider fails,0,no,1,3,0,1,0,watch=1
LOOKUP,Faster recipient lookup,0,no,6,1,0,2,0,lookup=800
NUMBERS,Buy more text throughput,0,no,0,2,0,1,40,sms=750
SPARE,Spare workers in every zone,0,no,1,5,0,1,30,spare=1`;

export const TEAM = `name,skill,weeks
Ana,backend,12
Bogdan,backend,12
Chen,backend,12
Divya,backend,12
Emeka,cloud,12
Farah,cloud,12
Goran,mobile,12
Hana,mobile,12
Ines,qa,12
Jonas,qa,12`;

/** What was on the slide before anybody measured: everything sales asked for, and the reliability item with a vendor behind it. */
export const DRAFT = ["REPLY", "SSO", "MAP", "SAFE", "NUMBERS"];

export const sample = (): Quarter => readQuarter(SETTINGS, WORK, TEAM);
