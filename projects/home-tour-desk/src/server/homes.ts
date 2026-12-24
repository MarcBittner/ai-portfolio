export type Kind = "buy" | "rent";

export interface Home {
  id: string;
  kind: Kind;
  street: string;
  area: string;
  beds: number;
  baths: number;
  sqft: number;
  /** Sale price, or rent per month. */
  price: number;
  hoa: number;
  pets: boolean;
  parking: boolean;
  agent: string;
}

export const AREAS = ["Alder Park", "Brickyard", "Cedar Flats", "Dockside"];
export const AGENTS = ["Priya", "Marcus", "Elena"];

const STREETS = ["Juniper Way", "Kiln Street", "Larkspur Ave", "Mill Row", "Orchard Lane", "Pilot Court"];

export const HOMES: Home[] = Array.from({ length: 24 }, (_, i) => {
  const kind: Kind = i % 2 === 0 ? "buy" : "rent";
  const beds = 1 + ((Math.floor(i / 2) * 3 + 1) % 4);
  const sqft = 520 + beds * 310 + ((i * 37) % 180);
  const areaIndex = (i * 3 + Math.floor(i / 4)) % AREAS.length;
  const premium = [1.18, 1.0, 0.9, 1.08][areaIndex];
  const price = kind === "buy" ? Math.round((sqft * 318 * premium) / 1000) * 1000 : Math.round((sqft * 1.85 * premium) / 25) * 25;
  return {
    id: `H-${101 + i}`,
    kind,
    street: `${210 + i * 13} ${STREETS[i % STREETS.length]}`,
    area: AREAS[areaIndex],
    beds,
    baths: beds >= 3 ? 2 : 1,
    sqft,
    price,
    hoa: kind === "buy" && i % 6 === 0 ? 240 : 0,
    pets: i % 3 !== 0,
    parking: i % 4 !== 1,
    agent: AGENTS[i % AGENTS.length],
  };
});
