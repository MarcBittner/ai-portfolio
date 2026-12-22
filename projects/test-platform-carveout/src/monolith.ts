export interface Module { id: string; name: string; tables: string[] }
export interface Operation { id: string; module: string; name: string; statements: string[] }

export const MODULES: Module[] = [
  { id: "clients", name: "Clients and projects", tables: ["clients", "projects"] },
  { id: "cycles", name: "Test cycles", tables: ["cycles", "assignments"] },
  { id: "testers", name: "Tester network", tables: ["testers"] },
  { id: "devices", name: "Device and payment coverage", tables: ["devices", "payment_methods"] },
  { id: "bugs", name: "Bug reports", tables: ["bugs"] },
  { id: "payouts", name: "Tester payouts", tables: ["payouts"] },
  { id: "readiness", name: "Release readiness", tables: ["readiness"] },
];

export const SCHEMA = `
CREATE TABLE clients(id INTEGER PRIMARY KEY, name TEXT);
CREATE TABLE projects(id INTEGER PRIMARY KEY, client_id INTEGER, name TEXT);
CREATE TABLE cycles(id INTEGER PRIMARY KEY, project_id INTEGER, state TEXT);
CREATE TABLE assignments(cycle_id INTEGER, tester_id INTEGER, device_id INTEGER);
CREATE TABLE testers(id INTEGER PRIMARY KEY, country TEXT, language TEXT, open_bugs INTEGER DEFAULT 0);
CREATE TABLE devices(id INTEGER PRIMARY KEY, tester_id INTEGER, model TEXT);
CREATE TABLE payment_methods(id INTEGER PRIMARY KEY, tester_id INTEGER, kind TEXT);
CREATE TABLE bugs(id INTEGER PRIMARY KEY, cycle_id INTEGER, tester_id INTEGER, device_id INTEGER, severity TEXT, title TEXT, state TEXT);
CREATE TABLE payouts(id INTEGER PRIMARY KEY, tester_id INTEGER, bug_id INTEGER, cents INTEGER);
CREATE TABLE readiness(cycle_id INTEGER PRIMARY KEY, blockers INTEGER);
`;

export const OPERATIONS: Operation[] = [
  { id: "open-cycle", module: "cycles", name: "Open a test cycle", statements: [
    "INSERT INTO cycles(project_id, state) SELECT projects.id, 'open' FROM projects JOIN clients ON clients.id = projects.client_id WHERE projects.id = ?",
    "INSERT INTO readiness(cycle_id, blockers) VALUES (last_insert_rowid(), 0)"] },
  { id: "match-testers", module: "cycles", name: "Match testers to a cycle", statements: [
    "INSERT INTO assignments(cycle_id, tester_id, device_id) SELECT ?, testers.id, devices.id FROM testers JOIN devices ON devices.tester_id = testers.id JOIN payment_methods ON payment_methods.tester_id = testers.id WHERE testers.country = ?"] },
  { id: "coverage", module: "devices", name: "Coverage by device and country", statements: [
    "SELECT devices.model, testers.country, COUNT(*) FROM devices JOIN testers ON testers.id = devices.tester_id GROUP BY 1, 2"] },
  { id: "file-bug", module: "bugs", name: "File a bug report", statements: [
    "INSERT INTO bugs(cycle_id, tester_id, device_id, severity, title, state) VALUES (?, ?, ?, ?, ?, 'new')",
    "UPDATE testers SET open_bugs = open_bugs + 1 WHERE id = ?",
    "UPDATE readiness SET blockers = blockers + 1 WHERE cycle_id = ?"] },
  { id: "approve-bug", module: "bugs", name: "Approve a bug and pay the tester", statements: [
    "UPDATE bugs SET state = 'approved' WHERE id = ?",
    "INSERT INTO payouts(tester_id, bug_id, cents) SELECT tester_id, id, 1500 FROM bugs WHERE id = ?"] },
  { id: "payout-run", module: "payouts", name: "Monthly payout run", statements: [
    "SELECT payouts.tester_id, SUM(payouts.cents) FROM payouts JOIN testers ON testers.id = payouts.tester_id JOIN payment_methods ON payment_methods.tester_id = testers.id GROUP BY 1"] },
  { id: "ship-report", module: "readiness", name: "Ship or hold report", statements: [
    "SELECT projects.name, readiness.blockers, COUNT(bugs.id) FROM readiness JOIN cycles ON cycles.id = readiness.cycle_id JOIN projects ON projects.id = cycles.project_id LEFT JOIN bugs ON bugs.cycle_id = cycles.id WHERE cycles.id = ? GROUP BY 1, 2"] },
];
