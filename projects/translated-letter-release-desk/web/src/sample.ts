import type { Read, Settings, Stream } from "./types";

export const SETTINGS: Settings = {
  limits: { action: 0.02, information: 0.05 }, stop: 0.1,
  hours: { Spanish: 40, Vietnamese: 18, Chinese: 14, "Haitian Creole": 8 },
};

const HARLOW = "Harlow County";
const NORVANE = "Norvane Labor Office";
const BRIGHT = "City of Brightwater";
const make = (partner: string, letter: string, language: string, stakes: Stream["stakes"], volume: number, readMin: number, handMin: number, fixed: number,
  templateHours: number, version: string, unread = 0): Stream =>
  ({ id: `${partner} / ${letter} / ${language}`, partner, letter, language, stakes, volume, readMin, handMin, fixed, templateHours, version, unread });

export const STREAMS: Stream[] = [
  make(HARLOW, "Interview appointment", "Spanish", "action", 260, 4, 12, 0, 0, "June prompt", 462),
  make(HARLOW, "Interview appointment", "Vietnamese", "action", 140, 4, 12, 0, 0, "December model"),
  make(HARLOW, "Benefits closing", "Spanish", "rights", 180, 8, 25, 40, 6, "June prompt"),
  make(HARLOW, "Benefits closing", "Haitian Creole", "rights", 45, 9, 30, 60, 6, "June prompt"),
  make(HARLOW, "Office news", "Chinese", "information", 300, 3, 10, 0, 0, "June prompt", 542),
  make(NORVANE, "Request for proof", "Spanish", "rights", 110, 6, 20, 50, 4, "November prompt"),
  make(NORVANE, "Request for proof", "Vietnamese", "rights", 60, 6, 20, 50, 4, "November prompt"),
  make(NORVANE, "Request for proof", "Haitian Creole", "rights", 70, 7, 24, 85, 5, "November prompt"),
  make(NORVANE, "Payment decision", "Chinese", "rights", 25, 10, 35, 40, 6, "November prompt"),
  make(BRIGHT, "Bill help reminder", "Spanish", "action", 400, 3, 10, 90, 3, "First prompt"),
  make(BRIGHT, "Bill help reminder", "Chinese", "action", 90, 3, 10, 90, 3, "First prompt"),
  make(BRIGHT, "Library news", "Haitian Creole", "information", 40, 3, 10, 0, 0, "First prompt"),
];

const read = (stream: number, date: string, version: string, reviewer: string, qualified: boolean, letters: number, serious = 0, note = ""): Read =>
  ({ stream: STREAMS[stream].id, date, version, reviewer, qualified, letters, serious, note });

export const READS: Read[] = [
  read(0, "2026-10-26", "June prompt", "Spanish 1", true, 210, 1, "Office address of the wrong branch"),
  read(0, "2026-11-16", "June prompt", "Spanish 2", true, 202, 1, "“Bring” became “send”"),
  read(1, "2026-10-19", "June prompt", "Vietnamese 1", true, 118),
  read(1, "2026-11-23", "June prompt", "Vietnamese 1", true, 118),
  read(1, "2026-12-14", "December model", "Vietnamese 2", true, 30),
  read(2, "2026-12-07", "June prompt", "Spanish 1", true, 176, 2, "Hearing deadline left out"),
  read(2, "2026-12-14", "June prompt", "Spanish 3", true, 180, 1, "Amount without its month"),
  read(3, "2026-12-14", "June prompt", "Creole 1", true, 38, 2, "“Closed” became “paused”"),
  read(4, "2026-11-23", "June prompt", "Chinese 1", true, 64),
  read(5, "2026-12-14", "November prompt", "Spanish 2", true, 104, 1, "Wrong form number"),
  read(6, "2026-12-14", "November prompt", "Vietnamese 2", true, 58),
  read(7, "2026-12-14", "November prompt", "Creole 1", true, 22, 1, "Proof of rent became proof of loan"),
  read(8, "2026-11-30", "November prompt", "Chinese 1", true, 32, 8, "“Overpaid” became “paid in full”"),
  read(8, "2026-12-07", "November prompt", "Chinese 1", true, 28, 6, "Overpaid again, and two amounts on the wrong line"),
  read(9, "2026-12-14", "First prompt", "Spanish 3", true, 120, 1, "Old phone number"),
  read(10, "2026-12-07", "First prompt", "Chinese 1", true, 95),
  read(10, "2026-12-14", "First prompt", "Volunteer 7", false, 80),
];

const INTERVIEW = `Your interview for food benefits is on 03/04/2027 at 9:30 AM.
Please bring proof of income and proof of address.
If you cannot come, call (555) 555-0134 before 03/02/2027.
If you miss the interview, we may deny your application.`;

const CLOSING = `Your food benefits will stop on 02/28/2027 because we did not receive your renewal form.
You have the right to a fair hearing. You must ask for a hearing by 03/30/2027.
If you ask before 02/28/2027, your benefits of $291.00 a month will continue until the decision.
Case number: SN-448210`;

/** Each faulty draft is Spanish and reads well. The mistakes are in the facts. */
export const LETTERS = [
  { name: "Interview appointment", english: INTERVIEW, faulty: `Su entrevista para los beneficios de alimentos es el 3 de abril de 2027 a las 9:30 a. m.
Traiga un comprobante de ingresos y un comprobante de domicilio.
Si no puede venir, llame al (555) 555-0143 antes del 2 de marzo de 2027.
Si falta a la entrevista, podríamos negar su solicitud.` },
  { name: "Benefits closing", english: CLOSING, faulty: `Sus beneficios de alimentos terminarán el 28 de febrero de 2027 porque no recibimos su formulario de renovación.
Usted tiene derecho a una feria. Debe pedir la audiencia pronto.
Si la pide antes del 28 de febrero de 2027, sus beneficios de $219.00 al mes continuarán hasta la decisión.
Número de caso: SN-448210` },
];
