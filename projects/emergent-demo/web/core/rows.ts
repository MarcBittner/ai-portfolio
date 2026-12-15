import { seededRandom } from "./apps";

export interface TableData {
  columns: string[];
  row: (i: number) => string[];
}

const NAMES = ["Trail shell", "Canvas tote", "Merino crew", "Field boots", "Rain cap", "Linen shirt", "Wool socks", "Day pack"];
const PEOPLE = ["Ana Reyes", "Ben Cho", "Caro Weiss", "Dev Patel", "Eli Novak", "Fay Moreau", "Gus Lindqvist", "Hana Sato"];
const FIRMS = ["Northwind Test Co", "Bluefin Sample Ltd", "Orchard Demo Inc", "Pine Street Mock LLC"];
const STAGES = ["lead", "qualified", "proposal", "won"];

export function tableData(source: string): TableData {
  if (source === "contacts") {
    return {
      columns: ["Name", "Company", "Stage", "Value"],
      row: (i) => {
        const r = seededRandom(i * 7919 + 3);
        return [`${PEOPLE[i % PEOPLE.length]} ${i + 1}`, FIRMS[Math.floor(r() * FIRMS.length)]!, STAGES[Math.floor(r() * STAGES.length)]!, `$${(500 + Math.floor(r() * 9500)).toLocaleString("en-US")}`];
      },
    };
  }
  return {
    columns: ["SKU", "Name", "Price", "Stock"],
    row: (i) => [`SKU-${100 + i}`, `${NAMES[i % NAMES.length]} ${["S", "M", "L", "XL"][i % 4]}`, `$${(18 + (i % 9) * 7.5).toFixed(2)}`, String((i * 13) % 40)],
  };
}
