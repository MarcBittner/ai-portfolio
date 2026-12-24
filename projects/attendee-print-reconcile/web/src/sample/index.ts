import client from "./client_list.csv?raw";
import printed from "./printed_fri.csv?raw";
import filtered from "./registration_filtered.csv?raw";
import monday from "./registration_mon.csv?raw";
import tuesday from "./registration_tue.csv?raw";

export const SAMPLE = { registration: monday, client, printed };
export const EXPORTS = {
  monday: { label: "Monday 16:00 export", text: monday },
  tuesday: { label: "Tuesday 06:30 export", text: tuesday },
  filtered: { label: "Export with a date filter left on", text: filtered },
};
