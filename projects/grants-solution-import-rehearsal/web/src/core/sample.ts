// The sample is written in the layout of an exported solution zip and goes through the same reader as an uploaded file.

type Cell = [field: string, label: string];
type Section = { name: string; label: string; cells: Cell[] };
type Files = Record<string, string>;

const NS = 'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"';
const label = (text: string) => `<LocalizedNames><LocalizedName description="${text}" languagecode="1033" /></LocalizedNames>`;

const column = (name: string, text: string, type: string, extra = "") => `
          <attribute PhysicalName="${name}">
            <Type>${type}</Type>
            <Name>${name}</Name>
            <LogicalName>${name}</LogicalName>
            <RequiredLevel>none</RequiredLevel>${extra}
            <displaynames><displayname description="${text}" languagecode="1033" /></displaynames>
          </attribute>`;

const choice = (name: string, text: string, options: [number, string][]) => column(name, text, "picklist", `
            <optionset Name="${name}">
              <OptionSetType>picklist</OptionSetType>
              <options>${options.map(([v, l]) => `
                <option value="${v}"><labels><label description="${l}" languagecode="1033" /></labels></option>`).join("")}
              </options>
            </optionset>`);

const form = (id: string, name: string, sections: Section[]) => `
      <FormXml><forms type="main"><systemform>
        <formid>{${id}}</formid>
        <form><tabs><tab name="general"><labels><label description="General" languagecode="1033" /></labels><columns><column width="100%"><sections>${sections.map((s) => `
          <section name="${s.name}"><labels><label description="${s.label}" languagecode="1033" /></labels><rows>${s.cells.map(([f, l]) => `
            <row><cell id="{cell-${f}}"><labels><label description="${l}" languagecode="1033" /></labels><control id="${f}" datafieldname="${f}" /></cell></row>`).join("")}
          </rows></section>`).join("")}
        </sections></column></columns></tab></tabs></form>
        ${label(name)}
      </systemform></forms></FormXml>`;

const view = (id: string, name: string, table: string, columns: string[], filter: string, order = "") => `
        <savedquery>
          <savedqueryid>{${id}}</savedqueryid>
          <layoutxml><grid name="resultset" object="0"><row name="result" id="${table}id">${columns.map((c) => `<cell name="${c}" width="150" />`).join("")}</row></grid></layoutxml>
          <fetchxml><fetch version="1.0" mapping="logical"><entity name="${table}">${columns.map((c) => `<attribute name="${c}" />`).join("")}${order}${filter}</entity></fetch></fetchxml>
          ${label(name)}
        </savedquery>`;

const entity = (name: string, text: string, columns: string, forms = "", views = "") => `
    <Entity>
      <Name LocalizedName="${text}" OriginalName="${text}">${name}</Name>
      <EntityInfo><entity Name="${name}"><attributes>${columns}
      </attributes></entity></EntityInfo>${forms}
      <SavedQueries><savedqueries>${views}
      </savedqueries></SavedQueries>
    </Entity>`;

const role = (id: string, name: string, privileges: [string, string][]) => `
    <Role id="{${id}}" name="${name}"><RolePrivileges>${privileges.map(([p, l]) => `
      <RolePrivilege name="${p}" level="${l}" />`).join("")}
    </RolePrivileges></Role>`;

export const IDS = {
  form: "5b0a6c1e-0d3f-4d53-9a51-2f7c1b8e4a10",
  view: "0c2f4e6a-8b1d-4f3a-9c5e-7d9b1f3a5c20",
  flow: "9e7d5c3b-1a2f-4e6d-8c4b-3a5f7e9d1b30",
  role: "3f5d7b9a-2c4e-4a6f-8e1d-5b7c9a3f1e40",
  reportView: "7a9c1e3f-5b7d-4c2e-9f4a-1d3b5f7c9e50",
};
const FLOW_FILE = `Workflows/Awardapprovalrouting-${IDS.flow.toUpperCase()}.json`;

function flow(second: boolean): string {
  const approval = (who: string, after: object) => ({
    runAfter: after, type: "OpenApiConnectionWebhook",
    inputs: { host: { connectionName: "shared_approvals", operationId: "StartAndWaitForAnApproval" },
      parameters: { approvalType: "Basic", "WebhookApprovalCreationInput/title": "Approve award", "WebhookApprovalCreationInput/assignedTo": who } },
  });
  const actions: Record<string, unknown> = { First_approval: approval("grants-lead@example.org", {}) };
  if (second) {
    actions.Award_is_above_the_limit = {
      runAfter: { First_approval: ["Succeeded"] }, type: "If",
      expression: { greaterOrEquals: ["@triggerOutputs()?['body/mg_awardamount']", "@parameters('Second approval limit (mg_SecondApprovalLimit)')"] },
      actions: { Second_approval: approval("@triggerOutputs()?['body/_mg_secondapprover_value']", {}) },
    };
  }
  return JSON.stringify({ properties: {
    connectionReferences: { shared_approvals: { connection: { connectionReferenceLogicalName: "mg_approvals" }, api: { name: "shared_approvals" } } },
    definition: {
      triggers: { When_an_award_is_submitted: { type: "OpenApiConnectionWebhook", inputs: { host: { operationId: "SubscribeWebhookTrigger" }, parameters: { "subscriptionRequest/entityname": "msnfp_award" } } } },
      actions,
    } }, schemaVersion: "1.0.0.0" }, null, 2);
}

const solutionXml = (name: string, text: string, version: string, managed: boolean, publisher: string, roots: string) => `<?xml version="1.0" encoding="utf-8"?>
<ImportExportXml version="9.2" ${NS}>
  <SolutionManifest>
    <UniqueName>${name}</UniqueName>
    ${label(text)}
    <Version>${version}</Version>
    <Managed>${managed ? 1 : 0}</Managed>
    <Publisher><UniqueName>${publisher}</UniqueName></Publisher>
    <RootComponents>${roots}
    </RootComponents>
    <MissingDependencies />
  </SolutionManifest>
</ImportExportXml>`;

const customizations = (entities: string, roles = "", workflows = "", references = "") => `<?xml version="1.0" encoding="utf-8"?>
<ImportExportXml ${NS}>
  <Entities>${entities}
  </Entities>
  <Roles>${roles}
  </Roles>
  <Workflows>${workflows}
  </Workflows>
  <connectionreferences>${references}
  </connectionreferences>
  <Languages><Language>1033</Language></Languages>
</ImportExportXml>`;

const workflowXml = `
    <Workflow WorkflowId="{${IDS.flow}}" Name="Award approval routing">
      <JsonFileName>/${FLOW_FILE}</JsonFileName>
      <Type>1</Type><Category>5</Category><StateCode>1</StateCode>
    </Workflow>`;
const reference = `
    <connectionreference connectionreferencelogicalname="mg_approvals"><connectionreferencedisplayname>Approvals</connectionreferencedisplayname><connectorid>/providers/Microsoft.PowerApps/apis/shared_approvals</connectorid></connectionreference>`;
const variable = (name: string, text: string) => `<environmentvariabledefinition schemaname="${name}">
  <displayname default="${text}"><label description="${text}" languagecode="1033" /></displayname>
  <type>100000001</type>
</environmentvariabledefinition>`;

const PENDING = '<filter type="and"><condition attribute="mg_approvedon" operator="null" /></filter>';
const PENDING_TWO = '<filter type="or"><condition attribute="mg_approvedon" operator="null" /><filter type="and"><condition attribute="mg_awardamount" operator="ge" value="25000" /><condition attribute="mg_secondapprovedon" operator="null" /></filter></filter>';
const BY_NOTICE = '<order attribute="msnfp_noticeofawarddate" descending="false" />';

const PAID = { scheduled: [913610000, "Scheduled"], sent: [913610001, "Sent"], cleared: [913610002, "Cleared"], failed: [913610003, "Failed"] } as const;
const BASE_STATUS = Object.values(PAID).map((o) => [...o] as [number, string]);
const FINANCE: [string, string][] = [["prvReadmsnfp_award", "Global"], ["prvReadmsnfp_disbursement", "Global"], ["prvAppendmsnfp_disbursement", "Global"]];

type Shape = {
  second: boolean; paidOn: boolean; auditNote: boolean; noticeColumn: boolean;
  status: [number, string][]; finance: [string, string][]; newFlow: boolean;
  /** A snapshot holds only the components that carry an unmanaged layer. */
  layersOnly?: boolean;
};

function parts(s: Shape) {
  const cols = [
    ...(s.layersOnly ? [] : [
      column("mg_awardamount", "Award amount", "money"),
      column("mg_approver", "Approver", "lookup"),
      column("mg_approvedon", "Approved on", "datetime"),
      ...(s.paidOn ? [column("mg_paidon", "Paid on", "datetime")] : []),
    ]),
    ...(s.second ? [column("mg_secondapprover", "Second approver", "lookup"), column("mg_secondapprovedon", "Second approval on", "datetime")] : []),
    ...(s.auditNote ? [column("mg_auditnote", "Auditor note", "nvarchar", "\n            <MaxLength>400</MaxLength>")] : []),
  ].join("");
  const sections: Section[] = [
    { name: "award", label: "Award", cells: [["msnfp_name", "Award name"], ["msnfp_requestid", "Grant request"], ["mg_awardamount", "Award amount"],
      ["msnfp_noticeofawarddate", "Notice of award date"], ...(s.paidOn ? [["mg_paidon", "Paid on"] as Cell] : [])] },
    { name: "approval", label: "Approval", cells: [["mg_approver", "Approver"], ["mg_approvedon", "Approved on"],
      ...(s.second ? [["mg_secondapprover", "Second approver"], ["mg_secondapprovedon", "Second approval on"]] as Cell[] : []),
      ...(s.auditNote ? [["mg_auditnote", "Auditor note"] as Cell] : [])] },
  ];
  const viewColumns = ["msnfp_name", "mg_awardamount", "mg_approver", ...(s.second ? ["mg_secondapprover"] : []), ...(s.noticeColumn ? ["msnfp_noticeofawarddate"] : [])];
  return {
    award: entity("msnfp_award", "Award", cols, form(IDS.form, "Award: grants officer", sections),
      view(IDS.view, "Awards awaiting approval", "msnfp_award", viewColumns, s.second ? PENDING_TWO : PENDING, s.noticeColumn ? BY_NOTICE : "")),
    disbursement: entity("msnfp_disbursement", "Disbursement", choice("mg_paymentstatus", "Payment status", s.status) + (s.second ? column("mg_paidon", "Paid on", "datetime") : "")),
    role: role(IDS.role, "Grants Finance", s.finance),
  };
}

function managed(version: string, s: Shape): Files {
  const p = parts(s);
  return {
    "solution.xml": solutionXml("MemberGrants", "Member Grants", version, true, "membergrants", `
      <RootComponent type="1" schemaName="msnfp_award" behavior="1" />
      <RootComponent type="1" schemaName="msnfp_disbursement" behavior="1" />
      <RootComponent type="20" id="{${IDS.role}}" behavior="0" />
      <RootComponent type="29" id="{${IDS.flow}}" behavior="0" />`),
    "customizations.xml": customizations(p.award + p.disbursement, p.role, workflowXml, reference),
    [FLOW_FILE]: flow(s.newFlow),
    ...(s.second ? { "environmentvariabledefinitions/mg_SecondApprovalLimit/environmentvariabledefinition.xml": variable("mg_SecondApprovalLimit", "Second approval limit") } : {}),
  };
}

const V23: Shape = { second: false, paidOn: true, auditNote: false, noticeColumn: false, status: BASE_STATUS, finance: FINANCE, newFlow: false };
const V24: Shape = { ...V23, second: true, paidOn: false, newFlow: true, status: [...BASE_STATUS, [913610004, "On hold"]], finance: [...FINANCE, ["prvReadmsnfp_report", "Global"]] };
const PROD: Shape = { ...V23, layersOnly: true, auditNote: true, noticeColumn: true, status: [...BASE_STATUS, [913610004, "Returned by payee"]], finance: [...FINANCE, ["prvWritemsnfp_disbursement", "Global"]] };
const V241: Shape = { ...V24, auditNote: true, noticeColumn: true, status: [...BASE_STATUS, [913610004, "Returned by payee"], [913610005, "On hold"]],
  finance: [...FINANCE, ["prvReadmsnfp_report", "Global"], ["prvWritemsnfp_disbursement", "Global"]] };

const prod = managed("1.0.0.0", PROD);

export const SAMPLE: { installed: Files; release: Files; rebuilt: Files; snapshot: Files; reporting: Files; settings: string; counts: Record<string, number> } = {
  installed: managed("2.3.0.0", V23),
  release: managed("2.4.0.0", V24),
  rebuilt: managed("2.4.1.0", V241),
  snapshot: { ...prod, "solution.xml": solutionXml("ProductionSnapshot", "Production snapshot", "1.0.0.0", false, "membergrants", "") },
  reporting: {
    "solution.xml": solutionXml("GrantReporting", "Grant Reporting", "1.4.0.0", true, "grantreporting", ""),
    "customizations.xml": customizations(entity("msnfp_award", "Award", "", "", view(IDS.reportView, "Awards paid this quarter", "msnfp_award", ["msnfp_name", "mg_paidon"],
      '<filter type="and"><condition attribute="mg_paidon" operator="this-fiscal-period" /></filter>'))),
  },
  settings: JSON.stringify({
    EnvironmentVariables: [{ SchemaName: "mg_SecondApprovalLimit", Value: "" }],
    ConnectionReferences: [{ LogicalName: "mg_approvals", ConnectionId: "4c1e7a905d2b4f0f8a63b1d7e925c840", ConnectorId: "/providers/Microsoft.PowerApps/apis/shared_approvals" }],
  }, null, 2),
  counts: { "msnfp_award.mg_paidon": 312, "msnfp_disbursement.mg_paymentstatus=913610004": 23 },
};
