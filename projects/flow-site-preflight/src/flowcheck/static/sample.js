// Made-up data: no real organisation, person or tenant.
const sp = (operationId, parameters) => ({ host: { connectionName: "shared_sharepointonline", operationId }, parameters });
const site = "https://example-dev.sharepoint.com/sites/Requests";

export const SAMPLE_FLOW = {
  name: "Purchase request approval",
  definition: {
    triggers: {
      When_a_request_changes: {
        type: "OpenApiConnection",
        inputs: sp("GetOnUpdatedItems", { dataset: site, table: "Purchase requests" }),
      },
    },
    actions: {
      Get_budget_lines: {
        type: "OpenApiConnection",
        inputs: sp("GetItems", { dataset: site, table: "Budgets" }),
      },
      Email_approver: {
        type: "OpenApiConnection",
        runAfter: { Get_budget_lines: ["Succeeded"] },
        inputs: {
          host: { connectionName: "shared_office365", operationId: "SendEmailV2" },
          parameters: { "emailMessage/To": "approvals@example.com", "emailMessage/Subject": "A request waits for you" },
        },
      },
      Post_to_finance_system: {
        type: "Http",
        runAfter: { Email_approver: ["Succeeded"] },
        inputs: {
          method: "POST",
          uri: "https://finance.example.net/api/requests",
          headers: { "x-api-key": "made-up-key-123456" },
        },
      },
      Mark_request_sent: {
        type: "OpenApiConnection",
        runAfter: { Post_to_finance_system: ["Succeeded"] },
        inputs: sp("PatchItem", { dataset: site, table: "Purchase requests", "item/Status/Value": "Sent" }),
      },
    },
  },
};

export const SAMPLE_POLICY = {
  sharepointonline: "business",
  office365: "business",
  teams: "business",
  commondataserviceforapps: "business",
  sql: "business",
  http: "nonBusiness",
  dropbox: "blocked",
  gmail: "nonBusiness",
};

export const SAMPLE_ACCESS = `item,type,list,principal,principaltype,role
Requests,site,,Requests Owners,group,Full Control
Requests,site,,Requests Members,group,Edit
Purchase requests,list,,Everyone except external users,everyone,Edit
Contracts,library,,pat.lee@example.com,user,Full Control
Contracts,library,,vendor@example.org,guest,Contribute
Contracts/Signed,folder,Contracts,sam.ortiz@example.com,user,Read
Budgets,list,,Finance Members,group,Read`;
