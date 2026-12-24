import type { Plan } from "./types";

export const SAMPLE_NOTE = `Great call with Bramble Pharma this morning. They want in: $180k a year, not signed yet but as good as.
I told them we go live by 27 January. They need to see the shipment history, single sign-on, and a nightly export into their warehouse.
Their security team also asked who changed what in the records. They don't need alerts.`;

/** Invented: a young company that joins shipment records from many carriers for its customers. */
export const SAMPLE: Plan = {
  from: "2027-01-04", until: "2027-04-02", buildDays: 4, support: 0.1,
  pieces: [
    { id: "apart", name: "Customer data kept apart", words: ["kept apart", "separate database", "isolation", "isolated", "data separation"], after: [], ways: [
      { id: "proper", kind: "proper", label: "Rules in the database for every table", days: 3, load: 0, undo: 0, undoPer: 0 },
      { id: "quick", kind: "quick", label: "Filter by customer in the code", days: 1, load: 0, undo: 3, undoPer: 1 },
    ] },
    { id: "originals", name: "Original files kept", words: ["original files", "raw files", "source files"], after: [], ways: [
      { id: "proper", kind: "proper", label: "Store each file untouched before reading it", days: 1.5, load: 0, undo: 0, undoPer: 0 },
      { id: "quick", kind: "quick", label: "Keep only the cleaned rows", days: 0.5, load: 0, undo: 0, undoPer: 0,
        oneWay: "Once a file is thrown away, a wrong mapping can never be repaired for the months already loaded." },
    ] },
    { id: "load", name: "Carrier files loaded", words: ["carrier files", "load files", "loading", "file loading"], after: ["apart", "originals"], ways: [
      { id: "proper", kind: "proper", label: "Mapping screen the customer can use", days: 6, load: 0, undo: 0, undoPer: 0 },
      { id: "quick", kind: "quick", label: "One script for each customer", days: 2.5, load: 0.25, undo: 4, undoPer: 0.5 },
      { id: "hand", kind: "hand", label: "Engineer cleans and loads each file", days: 0.5, load: 1, undo: 6, undoPer: 0 },
    ] },
    { id: "history", name: "Shipment history screen", words: ["shipment history", "history screen", "tracking screen"], after: ["load"], ways: [
      { id: "proper", kind: "proper", label: "Search and timeline in the product", days: 4, load: 0, undo: 0, undoPer: 0 },
      { id: "hand", kind: "hand", label: "Spreadsheet sent every Monday", days: 0.5, load: 0.4, undo: 4, undoPer: 0 },
    ] },
    { id: "match", name: "Shipments matched across carriers", words: ["matched across", "match shipments", "matching", "duplicates", "same shipment"], after: ["load"], ways: [
      { id: "proper", kind: "proper", label: "Scored match, doubtful pairs go to a person", days: 6, load: 0, undo: 0, undoPer: 0 },
      { id: "quick", kind: "quick", label: "Exact match on the reference number", days: 2, load: 0.3, undo: 5, undoPer: 0 },
    ] },
    { id: "signon", name: "Single sign-on", words: ["single sign-on", "single sign on", "sso", "okta", "saml"], after: ["apart"], ways: [
      { id: "proper", kind: "proper", label: "Own connection to each identity provider", days: 5, load: 0, undo: 0, undoPer: 0 },
      { id: "quick", kind: "quick", label: "Hosted login service", days: 1.5, load: 0, undo: 0, undoPer: 0 },
    ] },
    { id: "audit", name: "Record of who changed what", words: ["who changed what", "audit trail", "audit log", "change log"], after: ["apart"], ways: [
      { id: "proper", kind: "proper", label: "Every change written to its own table", days: 2, load: 0, undo: 0, undoPer: 0 },
      { id: "quick", kind: "quick", label: "Add it after launch", days: 0, load: 0, undo: 0, undoPer: 0,
        oneWay: "Changes made before the record exists can never be shown to an auditor." },
    ] },
    { id: "export", name: "Nightly export to the customer", words: ["export", "warehouse", "snowflake", "data share"], after: ["load"], ways: [
      { id: "proper", kind: "proper", label: "Scheduled, retried and checked", days: 4, load: 0, undo: 0, undoPer: 0 },
      { id: "hand", kind: "hand", label: "Engineer starts it each evening", days: 1, load: 0.5, undo: 3.5, undoPer: 0 },
    ] },
    { id: "alerts", name: "Alert when a file is late", words: ["alert", "alerts", "late file", "notification"], after: ["load"], ways: [
      { id: "proper", kind: "proper", label: "Message when a carrier misses its time", days: 2, load: 0, undo: 0, undoPer: 0 },
      { id: "hand", kind: "hand", label: "Look at the folder every morning", days: 0, load: 0.4, undo: 2, undoPer: 0 },
    ] },
  ],
  promises: [
    { id: "harbor", customer: "Harbor Lane Foods", date: "2027-01-22", worth: 60000, signed: true, needs: [{ piece: "history" }] },
    { id: "tern", customer: "Tern Grocers", date: "2027-02-12", worth: 90000, signed: true, needs: [{ piece: "history" }, { piece: "match" }] },
    { id: "oakfell", customer: "Oakfell Freight", date: "2027-03-05", worth: 45000, signed: false, needs: [{ piece: "history" }, { piece: "export" }, { piece: "alerts" }] },
  ],
};
