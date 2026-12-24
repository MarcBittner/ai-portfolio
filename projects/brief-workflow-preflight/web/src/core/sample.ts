import type { Brief, Setup, Workflow } from "./types";

const main = (...names: string[]) => names.map((node) => ({ node, type: "main", index: 0 }));

export const FORM = "Client brief form";

const BRIEF_TEXT = `=Write three campaign ideas for this brief, two sentences each.
Client: {{ $('Client brief form').first().json['Client'] }}
Product: {{ $('Client brief form').first().json['Product name'] }}
Audience: {{ $('Client brief form').first().json['Audience'] }}
Languages: {{ $('Client brief form').first().json['Languages'] }}
Key message: {{ $('Client brief form').first().json['Key message'] }}
Media budget: {{ $('Client brief form').first().json['Media budget'] }}
Past work to build on: {{ JSON.stringify($json.work) }}`;

const field = (fieldLabel: string, fieldType = "text", options?: string[]) => ({
  fieldLabel,
  fieldType,
  requiredField: true,
  ...(options ? { fieldOptions: { values: options.map((option) => ({ option })) } } : {}),
});

export const sampleWorkflow = (): Workflow => ({
  name: "Client brief to first campaign ideas",
  nodes: [
    {
      id: "1", name: FORM, type: "n8n-nodes-base.formTrigger", typeVersion: 2.2, position: [0, 200],
      parameters: {
        formTitle: "New client brief",
        formFields: {
          values: [
            field("Client"), field("Product name"), field("Audience"), field("Languages"),
            field("Key message", "textarea"), field("Media budget"),
            field("Client contact email", "email"), field("Turnaround", "dropdown", ["Standard", "Rush"]),
          ],
        },
        options: {},
      },
    },
    {
      id: "2", name: "Past work library", type: "n8n-nodes-base.googleSheets", typeVersion: 4.5, position: [220, 200],
      parameters: {
        operation: "read",
        documentId: { __rl: true, value: "past-work", mode: "id" },
        sheetName: { __rl: true, value: "gid=0", mode: "list" },
        options: {},
      },
    },
    {
      id: "3", name: "Collect past work", type: "n8n-nodes-base.aggregate", typeVersion: 1, position: [440, 200],
      parameters: { aggregate: "aggregateAllItemData", destinationFieldName: "work", options: {} },
    },
    {
      id: "4", name: "Write the prompt", type: "n8n-nodes-base.set", typeVersion: 3.4, position: [660, 200],
      parameters: {
        assignments: { assignments: [{ id: "a1", name: "prompt", type: "string", value: BRIEF_TEXT }] },
        options: {},
      },
    },
    {
      id: "5", name: "Rush job?", type: "n8n-nodes-base.if", typeVersion: 2.2, position: [880, 200],
      parameters: {
        conditions: {
          options: { caseSensitive: true, leftValue: "", typeValidation: "strict", version: 2 },
          combinator: "and",
          conditions: [
            {
              id: "c1",
              leftValue: "={{ $('Client brief form').first().json['Turnaround'] }}",
              rightValue: "Rush",
              operator: { type: "string", operation: "equals" },
            },
          ],
        },
        options: {},
      },
    },
    {
      id: "6", name: "Quick drafter", type: "n8n-nodes-base.httpRequest", typeVersion: 4.2, position: [1100, 80],
      onError: "continueRegularOutput",
      parameters: {
        method: "POST",
        url: "https://api.quickdraft.example/v1/chat/completions",
        sendBody: true,
        specifyBody: "json",
        jsonBody: "={{ JSON.stringify({ model: 'quick-1', messages: [{ role: 'user', content: $json.prompt }] }) }}",
        options: {},
      },
    },
    {
      id: "7", name: "Email rush ideas", type: "n8n-nodes-base.gmail", typeVersion: 2.1, position: [1320, 80],
      parameters: {
        sendTo: "={{ $('Client brief form').first().json['Client contact email'] }}",
        subject: "Your first campaign ideas",
        emailType: "text",
        message: "=Hello,\n\nHere are the first ideas:\n\n{{ $json.choices[0].message.content }}",
        options: {},
      },
    },
    {
      id: "8", name: "Studio writer", type: "@n8n/n8n-nodes-langchain.openAi", typeVersion: 1.8, position: [1100, 320],
      parameters: {
        modelId: { __rl: true, value: "gpt-4o", mode: "list" },
        messages: { values: [{ content: "={{ $json.prompt }}" }] },
        options: {},
      },
    },
    {
      id: "9", name: "Ask account lead", type: "n8n-nodes-base.slack", typeVersion: 2.3, position: [1320, 320],
      parameters: {
        operation: "sendAndWait",
        select: "channel",
        channelId: { __rl: true, value: "account-leads", mode: "name" },
        message: "=OK to send these ideas to the client?\n\n{{ $json.message.content }}",
        approvalOptions: { values: { approvalType: "double" } },
        options: {},
      },
    },
    {
      id: "10", name: "Email the ideas", type: "n8n-nodes-base.gmail", typeVersion: 2.1, position: [1540, 320],
      parameters: {
        sendTo: "={{ $('Client brief form').first().json['Client contact email'] }}",
        subject: "Your first campaign ideas",
        emailType: "text",
        message: "=Hello,\n\nHere are the first ideas:\n\n{{ $('Studio writer').first().json.message.content }}",
        options: {},
      },
    },
  ],
  connections: {
    [FORM]: { main: [main("Past work library")] },
    "Past work library": { main: [main("Collect past work")] },
    "Collect past work": { main: [main("Write the prompt")] },
    "Write the prompt": { main: [main("Rush job?")] },
    "Rush job?": { main: [main("Quick drafter"), main("Studio writer")] },
    "Quick drafter": { main: [main("Email rush ideas")] },
    "Studio writer": { main: [main("Ask account lead")] },
    "Ask account lead": { main: [main("Email the ideas")] },
  },
  settings: { executionOrder: "v1" },
  active: false,
});

export const sampleSetup = (): Setup => ({
  goLive: "2027-01-11",
  clientField: "Client",
  contactField: "Client contact email",
  ownDomain: "agency.example",
  fields: [
    { name: "Client", level: 1 },
    { name: "Product name", level: 3, liftsOn: "2027-02-06" },
    { name: "Audience", level: 0 },
    { name: "Languages", level: 0 },
    { name: "Key message", level: 0 },
    { name: "Media budget", level: 2 },
    { name: "Client contact email", level: 2 },
    { name: "Turnaround", level: 0 },
  ],
  tools: [
    {
      key: "api.quickdraft.example", name: "Quickdraft, free plan", workspace: false, agreement: false,
      trains: true, keepsDays: 90, writes: true, reaches: "inside",
    },
    {
      key: "openAi", name: "Studio writer model, agency contract", workspace: false, agreement: true,
      trains: false, keepsDays: 0, writes: true, reaches: "inside",
    },
    {
      key: "gmail", name: "Agency Gmail", workspace: true, agreement: true,
      trains: false, keepsDays: 0, writes: false, reaches: "recipient",
    },
    {
      key: "slack", name: "Agency Slack", workspace: true, agreement: true,
      trains: false, keepsDays: 0, writes: false, reaches: "inside",
    },
    {
      key: "googleSheets", name: "Agency Google Sheets", workspace: true, agreement: true,
      trains: false, keepsDays: 0, writes: false, reaches: "inside",
    },
  ],
  sources: [
    {
      node: "Past work library", holds: "all", level: 0, clientColumn: "client",
      rows: [
        { client: "Golden Kettle Tea", campaign: "Reunion table", line: "Every cup finds its way home", result: "Unaided recall up 9 points" },
        { client: "Alder Lane Tea", campaign: "First pour", line: "Pour one for the people who raised you", result: "4,100 store visits" },
        { client: "Harbor Street Bank", campaign: "Two languages, one plan", line: "Ask in the language you dream in", result: "1,250 new accounts" },
        { client: "Alder Lane Tea", campaign: "Quiet hour", line: "The house goes still at four", result: "18% repeat purchase" },
      ],
    },
  ],
});

export const sampleBrief = (): Brief => ({
  Client: "Alder Lane Tea",
  "Product name": "Moonrise Oolong",
  Audience: "Chinese American families in Los Angeles, ages 25 to 44",
  Languages: "English and Traditional Chinese",
  "Key message": "A Lunar New Year tea for the family you choose",
  "Media budget": "$640,000",
  "Client contact email": "brand.lead@alderlane.example",
  Turnaround: "Standard",
});
