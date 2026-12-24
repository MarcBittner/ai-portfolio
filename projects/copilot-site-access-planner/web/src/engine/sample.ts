/* An invented research office. Nobody in it exists. */
export const SAMPLE = `[people]
person,email,kind
Amara Osei,amara.osei@analysis.example,member
Jonas Reiter,jonas.reiter@analysis.example,member
Priya Nair,priya.nair@analysis.example,member
Tomas Vidal,tomas.vidal@analysis.example,member
Helen Brandt,helen.brandt@analysis.example,member
Kofi Mensah,kofi.mensah@analysis.example,member
Lucia Ferri,lucia.ferri@analysis.example,member
Owen Hartley,owen.hartley@analysis.example,member
Sana Malik,sana.malik@analysis.example,member
Viktor Lund,viktor.lund@analysis.example,member
Bea Castell,bea.castell@analysis.example,member
Dmitri Volkov,dmitri.volkov@analysis.example,member
Grace Okoro,grace.okoro@analysis.example,member
Henrik Dahl,henrik.dahl@analysis.example,member
Mina Park,mina.park@analysis.example,member
Paulo Reis,paulo.reis@analysis.example,member
Aisha Rahman,aisha.rahman@analysis.example,member
Colin Webb,colin.webb@analysis.example,member
Elena Petrova,elena.petrova@analysis.example,member
Farid Haddad,farid.haddad@analysis.example,member
Nora Quist,nora.quist@analysis.example,member
Yusuf Demir,yusuf.demir@analysis.example,member
Carmen Soto,carmen.soto@analysis.example,member
Derek Lyle,derek.lyle@analysis.example,member
Ingrid Moe,ingrid.moe@analysis.example,member
Wanda Pike,wanda.pike@analysis.example,member
Ruth Calder,ruth.calder@analysis.example,member
Simon Achebe,simon.achebe@analysis.example,member
Tessa Grant,tessa.grant@analysis.example,member
Ines Varga,ines.varga@analysis.example,member
Marcus Bell,marcus.bell@analysis.example,member
Oleg Sidor,oleg.sidor@analysis.example,member
Zara Khan,zara.khan@analysis.example,member
Leo Marsh,leo.marsh@analysis.example,member
Rosa Lind,rosa.lind@analysis.example,member
Uma Devi,uma.devi@analysis.example,member
Gil Navarro,gil@vendor.example,guest
[groups]
group,member
Budget Analysis,Amara Osei
Budget Analysis,Jonas Reiter
Budget Analysis,Priya Nair
Budget Analysis,Tomas Vidal
Budget Analysis,Helen Brandt
Budget Analysis,Kofi Mensah
Budget Analysis,Lucia Ferri
Budget Analysis,Owen Hartley
Budget Analysis,Sana Malik
Budget Analysis,Viktor Lund
Tax Analysis,Bea Castell
Tax Analysis,Dmitri Volkov
Tax Analysis,Grace Okoro
Tax Analysis,Henrik Dahl
Tax Analysis,Mina Park
Tax Analysis,Paulo Reis
Health Analysis,Aisha Rahman
Health Analysis,Colin Webb
Health Analysis,Elena Petrova
Health Analysis,Farid Haddad
Health Analysis,Nora Quist
Health Analysis,Yusuf Demir
Human Resources,Carmen Soto
Human Resources,Derek Lyle
Human Resources,Ingrid Moe
Human Resources,Wanda Pike
Payroll,Carmen Soto
Payroll,Derek Lyle
Directors Office,Ruth Calder
Directors Office,Simon Achebe
Directors Office,Tessa Grant
IT Operations,Ines Varga
IT Operations,Marcus Bell
IT Operations,Oleg Sidor
IT Operations,Zara Khan
Communications,Leo Marsh
Communications,Rosa Lind
Communications,Uma Devi
Analysis Divisions,Budget Analysis
Analysis Divisions,Tax Analysis
Analysis Divisions,Health Analysis
All Staff,Analysis Divisions
All Staff,Human Resources
All Staff,Directors Office
All Staff,IT Operations
All Staff,Communications
Estimates Team,Budget Analysis
Estimates Team,Bea Castell
Estimates Team,Aisha Rahman
Estimates Team,Colin Webb
Contracts Team,Marcus Bell
Contracts Team,Zara Khan
Contracts Team,Ruth Calder
Contracts Team,Simon Achebe
[sites]
site,url,kind,team,items,owner,holds_sensitive
Bill cost estimates,https://analysis.sharepoint.example/sites/estimates,site,Estimates Team,48200,yes,yes
Contract evaluations,https://analysis.sharepoint.example/sites/contracts,site,Contracts Team,620000,yes,yes
Personnel actions,https://analysis.sharepoint.example/sites/personnel,site,Human Resources,9100,yes,yes
OneDrive of a departed analyst,https://analysis-my.sharepoint.example/personal/former_analyst,onedrive,Health Analysis,3400,no,no
Staff hub,https://analysis.sharepoint.example/sites/hub,site,All Staff,15500,yes,no
Methods and training,https://analysis.sharepoint.example/sites/methods,site,All Staff,2700,yes,no
[files]
site,path,list,item_id,sensitive,label,audience
Bill cost estimates,/Estimates/Farm bill score v7.xlsx,Estimates,11,Unreleased cost estimate,Confidential,
Bill cost estimates,/Estimates/Highway bill score v3.xlsx,Estimates,12,Unreleased cost estimate,Confidential,
Bill cost estimates,/Estimates/Committee requests/Drug price request.docx,Estimates,31,Confidential committee request,,
Bill cost estimates,/Estimates/Committee requests/Tax credit request.docx,Estimates,32,Confidential committee request,,
Bill cost estimates,/Published/Budget outlook tables.xlsx,Published,51,,,
Contract evaluations,/Contracts/Evaluations/Data center bids.xlsx,Contracts,71,Bid prices and scores,,
Contract evaluations,/Contracts/Vendor uploads/Delivery schedule.xlsx,Contracts,72,,,
Personnel actions,/Personnel/Performance plans.xlsx,Personnel,81,Performance ratings,,
Personnel actions,/Personnel/Payroll/Salary bands and SSN.xlsx,Personnel,82,Salaries and social security numbers,Confidential,Payroll
OneDrive of a departed analyst,/Documents/Cost model/Medicare claims extract.xlsx,Documents,91,Health records extract,,
OneDrive of a departed analyst,/Documents/Cost model/Model notes.docx,Documents,92,Unreleased cost estimate,,
Staff hub,/Shared/Holiday calendar.docx,Shared,101,,,
Staff hub,/Shared/Emergency contacts.xlsx,Shared,102,Home addresses and phone numbers,,Human Resources
Methods and training,/Guides/Estimating handbook.docx,Guides,111,,,
[access]
site,scope,via,principal,role,link_id,redeemed
Bill cost estimates,/,Estimates Owners,Ines Varga,Full Control,,
Bill cost estimates,/,Estimates Members,Budget Analysis,Edit,,
Bill cost estimates,/,Estimates Visitors,Everyone except external users,Read,,
Bill cost estimates,/Estimates/Committee requests,,Estimates Team,Edit,,
Bill cost estimates,/Estimates/Committee requests,,All Staff,Read,,
Bill cost estimates,/Published,,Everyone except external users,Read,,
Bill cost estimates,/Estimates/Highway bill score v3.xlsx,,Organization link,Read,lnk-4471,Dmitri Volkov;Mina Park
Contract evaluations,/,,Contracts Team,Edit,,
Contract evaluations,/Contracts/Evaluations,,Contracts Team,Edit,,
Contract evaluations,/Contracts/Evaluations,,All Staff,Read,,
Contract evaluations,/Contracts/Vendor uploads,,Contracts Team,Edit,,
Contract evaluations,/Contracts/Vendor uploads,,Gil Navarro,Contribute,,
Personnel actions,/,Personnel Members,Human Resources,Edit,,
Personnel actions,/,Personnel Visitors,Everyone except external users,Read,,
Personnel actions,/Personnel/Payroll,,Payroll,Edit,,
Personnel actions,/Personnel/Payroll,,Organization link,Read,lnk-2093,Grace Okoro;Leo Marsh
OneDrive of a departed analyst,/Documents/Cost model,,Everyone except external users,Edit,,
OneDrive of a departed analyst,/Documents/Cost model,,Anyone link,Read,lnk-8810,
Staff hub,/,,Everyone except external users,Read,,
Staff hub,/,,Human Resources,Edit,,
Methods and training,/,,Everyone except external users,Read,,
Methods and training,/,,Budget Analysis,Edit,,
[activity]
person,site,path,days_ago
Amara Osei,Bill cost estimates,/Estimates/Farm bill score v7.xlsx,1
Bea Castell,Bill cost estimates,/Estimates/Farm bill score v7.xlsx,3
Aisha Rahman,Bill cost estimates,/Estimates/Highway bill score v3.xlsx,6
Colin Webb,Bill cost estimates,/Estimates/Committee requests/Drug price request.docx,9
Rosa Lind,Bill cost estimates,/Estimates/Farm bill score v7.xlsx,4
Uma Devi,Bill cost estimates,/Published/Budget outlook tables.xlsx,2
Henrik Dahl,Bill cost estimates,/Published/Budget outlook tables.xlsx,8
Leo Marsh,Bill cost estimates,/Published/Budget outlook tables.xlsx,11
Mina Park,Bill cost estimates,/Estimates/Highway bill score v3.xlsx,140
Marcus Bell,Contract evaluations,/Contracts/Evaluations/Data center bids.xlsx,2
Gil Navarro,Contract evaluations,/Contracts/Vendor uploads/Delivery schedule.xlsx,5
Ingrid Moe,Personnel actions,/Personnel/Performance plans.xlsx,2
Carmen Soto,Personnel actions,/Personnel/Payroll/Salary bands and SSN.xlsx,1
Farid Haddad,OneDrive of a departed analyst,/Documents/Cost model/Medicare claims extract.xlsx,12
Yusuf Demir,OneDrive of a departed analyst,/Documents/Cost model/Model notes.docx,20
Owen Hartley,Staff hub,/Shared/Holiday calendar.docx,7
Tessa Grant,Staff hub,/Shared/Holiday calendar.docx,15
Wanda Pike,Staff hub,/Shared/Emergency contacts.xlsx,30
Paulo Reis,Methods and training,/Guides/Estimating handbook.docx,3
`;

/** The same tenant exported again on the morning of the change: overnight someone shared a new folder with all staff. */
export const SAMPLE_NEWER = SAMPLE
  .replace("[access]\n", `Bill cost estimates,/Estimates/Revised scores/Farm bill score v8.xlsx,Estimates,61,Unreleased cost estimate,,\n[access]\n`)
  .replace("[activity]\n", `Bill cost estimates,/Estimates/Revised scores,,Estimates Team,Edit,,\nBill cost estimates,/Estimates/Revised scores,,All Staff,Read,,\n[activity]\n`);
