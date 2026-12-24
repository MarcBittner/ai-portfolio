import agreementLines from "../sample/agreement_lines.csv?raw";
import agreements from "../sample/agreements.csv?raw";
import amendments from "../sample/amendments.csv?raw";
import contractLines from "../sample/contract_lines.csv?raw";
import contracts from "../sample/contracts.csv?raw";
import openOrders from "../sample/open_orders.csv?raw";
import suppliers from "../sample/suppliers.csv?raw";
import targetSites from "../sample/target_sites.csv?raw";
import units from "../sample/units.csv?raw";
import type { FileName } from "./parse";

export const SAMPLE: Record<FileName, string> = {
  contracts, contract_lines: contractLines, amendments, agreements, agreement_lines: agreementLines,
  open_orders: openOrders, suppliers, target_sites: targetSites, units,
};
