'use strict';
// Invented sample data for a health system service desk.
const SYSTEMS = [
  { id: 'records', name: 'Patient records', patientData: true, roles: ['nurse', 'clinician', 'front desk', 'administrator'] },
  { id: 'scheduling', name: 'Clinic scheduling', patientData: false, roles: ['front desk', 'scheduler', 'administrator'] },
  { id: 'reporting', name: 'Quality reporting', patientData: false, roles: ['viewer', 'analyst', 'administrator'] },
];

const BACKLOG = [
  { id: 'access', name: 'System access for new or moved staff', ticketsPerMonth: 312, minutesEach: 25, reopenedPct: 14, votes: 9, effortDays: 8, automatable: 0.8, built: true },
  { id: 'password', name: 'Password and sign-in device reset', ticketsPerMonth: 540, minutesEach: 8, reopenedPct: 5, votes: 4, effortDays: 10, automatable: 0.7 },
  { id: 'offboard', name: 'Remove access when staff leave', ticketsPerMonth: 96, minutesEach: 35, reopenedPct: 11, votes: 12, effortDays: 9, automatable: 0.8 },
  { id: 'software', name: 'Standard software install', ticketsPerMonth: 188, minutesEach: 20, reopenedPct: 6, votes: 3, effortDays: 12, automatable: 0.6 },
  { id: 'mailbox', name: 'Shared mailbox membership', ticketsPerMonth: 74, minutesEach: 12, reopenedPct: 9, votes: 2, effortDays: 4, automatable: 0.9 },
  { id: 'vpn', name: 'Remote access request', ticketsPerMonth: 61, minutesEach: 30, reopenedPct: 18, votes: 6, effortDays: 11, automatable: 0.5 },
  { id: 'printer', name: 'Label printer fault on a ward', ticketsPerMonth: 133, minutesEach: 22, reopenedPct: 21, votes: 7, effortDays: 20, automatable: 0.2 },
];

module.exports = { SYSTEMS, BACKLOG };
