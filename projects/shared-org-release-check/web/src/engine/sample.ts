import caseTrigger from '../../sample/production/triggers/CaseTrigger.trigger';
import subjectRule from '../../sample/production/objects/Case/validationRules/Subject_Required.validationRule-meta.xml';
import escalation from '../../sample/safety/triggers/CaseSafetyEscalation.trigger';
import emailFlow from '../../sample/helpdesk/flows/Case_Email_Service_Level.flow-meta.xml';
import centerRule from '../../sample/dataquality/objects/Case/validationRules/Center_Required_On_High.validationRule-meta.xml';
import centerField from '../../sample/dataquality/objects/Case/fields/Center__c.field-meta.xml';
import reporting from '../../sample/reporting/permissionsets/Case_Reporting.permissionset-meta.xml';
import { defaultStandards } from './standards';
import type { Release, Save } from './types';

const agent = () => ({ profile: 'Service Agent', permissions: [] as string[] });
const integration = () => ({ profile: 'Integration', permissions: [] as string[] });

function saves(): Save[] {
  return [
    {
      id: 'feed', name: 'Monitoring feed opens a safety alert case', owner: 'production', object: 'Case', user: integration(), before: null,
      values: { Subject: 'Pressure sensor alarm', Type: 'Safety', Origin: 'API' }, expect: { result: 'saved' },
    },
    {
      id: 'nightly', name: 'Nightly sync closes an old high priority case', owner: 'production', object: 'Case', user: integration(),
      before: { Subject: 'Valve inspection', Status: 'Working', Priority: 'High', Origin: 'Phone' },
      values: { Status: 'Closed' }, expect: { result: 'saved' },
    },
    {
      id: 'hazard-email', name: 'Agent logs a safety hazard from an email', owner: 'safety', object: 'Case', user: agent(), before: null,
      values: { Subject: 'Blocked emergency exit', Type: 'Safety', Origin: 'Email', Center__c: 'North Campus' },
      expect: { result: 'saved', fields: { Priority: 'High' } },
    },
    {
      id: 'routine-email', name: 'Agent logs a routine question from an email', owner: 'helpdesk', object: 'Case', user: agent(), before: null,
      values: { Subject: 'Badge question', Type: 'Question', Origin: 'Email' }, expect: { result: 'saved', fields: { Priority: 'Medium' } },
    },
    {
      id: 'no-center', name: 'A high priority case with no center is refused', owner: 'dataquality', object: 'Case', user: agent(), before: null,
      values: { Subject: 'Coolant leak', Priority: 'High', Origin: 'Phone' }, expect: { result: 'blocked' },
    },
  ];
}

export function sampleRelease(): Release {
  return {
    production: [
      { path: 'triggers/CaseTrigger.trigger', text: caseTrigger },
      { path: 'objects/Case/validationRules/Subject_Required.validationRule-meta.xml', text: subjectRule },
    ],
    changeSets: [
      {
        id: 'safety', team: 'Safety', summary: 'Safety cases become High priority and escalated', mustShip: true,
        files: [{ path: 'triggers/CaseSafetyEscalation.trigger', text: escalation }],
      },
      {
        id: 'helpdesk', team: 'Help Desk', summary: 'Email cases get a Medium service level', mustShip: false,
        files: [{ path: 'flows/Case_Email_Service_Level.flow-meta.xml', text: emailFlow }],
      },
      {
        id: 'dataquality', team: 'Data Quality', summary: 'High priority cases must name a center', mustShip: false,
        files: [
          { path: 'objects/Case/validationRules/Center_Required_On_High.validationRule-meta.xml', text: centerRule },
          { path: 'objects/Case/fields/Center__c.field-meta.xml', text: centerField },
        ],
      },
      {
        id: 'reporting', team: 'Reporting', summary: 'Permission set for case reporting', mustShip: false,
        files: [{ path: 'permissionsets/Case_Reporting.permissionset-meta.xml', text: reporting }],
      },
    ],
    saves: saves(),
    standards: defaultStandards(),
  };
}
