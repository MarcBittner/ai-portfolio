export type Category = "floor tile" | "wall tile" | "countertop" | "wood flooring" | "paint" | "faucet" | "light fixture" | "vanity";
export type Unit = "sqft" | "gallon" | "each";
export interface Product {
  sku: string; supplier: SupplierId; category: Category; name: string; unit: Unit;
  /** Sold in whole packs of this many units. */
  pack: number; priceCents: number; leadDays: number; attrs: string[];
}
export type SupplierId = "northgate" | "harbor" | "alder";
export const SUPPLIERS: Record<SupplierId, string> = { northgate: "Northgate Tile & Stone", harbor: "Harbor Supply", alder: "Alder & Oak" };

const p = (sku: string, supplier: SupplierId, category: Category, name: string, unit: Unit, pack: number, price: number, leadDays: number, attrs: string): Product =>
  ({ sku, supplier, category, name, unit, pack, priceCents: Math.round(price * 100), leadDays, attrs: attrs.split(",") });

export const CATALOG: Product[] = [
  p("NG-FT-101", "northgate", "floor tile", "Porcelain floor tile 12x24 matte gray", "sqft", 15.5, 3.89, 6, "porcelain,12x24,matte,gray"),
  p("NG-FT-102", "northgate", "floor tile", "Porcelain floor tile 12x24 polished white", "sqft", 15.5, 4.35, 6, "porcelain,12x24,polished,white"),
  p("NG-FT-103", "northgate", "floor tile", "Porcelain floor tile 24x24 matte beige", "sqft", 16, 4.6, 9, "porcelain,24x24,matte,beige"),
  p("HS-FT-201", "harbor", "floor tile", "Ceramic floor tile 12x12 matte gray", "sqft", 11, 1.95, 4, "ceramic,12x12,matte,gray"),
  p("HS-FT-202", "harbor", "floor tile", "Porcelain floor tile 12x24 matte charcoal", "sqft", 15.5, 3.55, 5, "porcelain,12x24,matte,charcoal"),
  p("NG-WT-301", "northgate", "wall tile", "Ceramic subway wall tile 3x6 glossy white", "sqft", 12.5, 2.4, 3, "ceramic,subway,3x6,glossy,white"),
  p("NG-WT-302", "northgate", "wall tile", "Ceramic subway wall tile 3x6 matte white", "sqft", 12.5, 2.65, 3, "ceramic,subway,3x6,matte,white"),
  p("NG-WT-303", "northgate", "wall tile", "Glazed zellige wall tile 4x4 sage green", "sqft", 5.4, 11.8, 21, "zellige,4x4,glossy,green,sage"),
  p("HS-WT-304", "harbor", "wall tile", "Ceramic subway wall tile 4x12 glossy white", "sqft", 10.7, 3.1, 4, "ceramic,subway,4x12,glossy,white"),
  p("NG-CT-401", "northgate", "countertop", "Quartz countertop slab 3cm white veined", "sqft", 1, 62, 14, "quartz,3cm,white,veined"),
  p("NG-CT-402", "northgate", "countertop", "Quartz countertop slab 2cm white solid", "sqft", 1, 48, 12, "quartz,2cm,white,solid"),
  p("NG-CT-403", "northgate", "countertop", "Granite countertop slab 3cm black polished", "sqft", 1, 55, 16, "granite,3cm,black,polished"),
  p("AO-CT-404", "alder", "countertop", "Butcher block countertop 1.5in oak", "sqft", 1, 34, 10, "butcher,block,wood,oak,1.5in"),
  p("AO-WF-501", "alder", "wood flooring", "Engineered white oak plank 7in natural", "sqft", 23.3, 6.2, 12, "engineered,oak,white,7in,natural"),
  p("AO-WF-502", "alder", "wood flooring", "Engineered white oak plank 5in smoked", "sqft", 22, 5.75, 12, "engineered,oak,white,5in,smoked"),
  p("AO-WF-503", "alder", "wood flooring", "Solid red oak strip 3.25in unfinished", "sqft", 20, 4.9, 8, "solid,oak,red,3.25in,unfinished"),
  p("HS-WF-504", "harbor", "wood flooring", "Luxury vinyl plank 7in natural oak look", "sqft", 24, 2.75, 3, "vinyl,lvp,7in,natural,oak"),
  p("HS-PT-601", "harbor", "paint", "Interior paint eggshell warm white", "gallon", 1, 42, 2, "interior,eggshell,white,warm"),
  p("HS-PT-602", "harbor", "paint", "Interior paint satin warm white", "gallon", 1, 45, 2, "interior,satin,white,warm"),
  p("HS-PT-603", "harbor", "paint", "Interior paint eggshell sage green", "gallon", 1, 44, 2, "interior,eggshell,green,sage"),
  p("HS-PT-604", "harbor", "paint", "Interior paint matte navy", "gallon", 1, 46, 3, "interior,matte,navy,blue"),
  p("HS-FA-701", "harbor", "faucet", "Single-hole bathroom faucet brushed nickel", "each", 1, 118, 5, "bathroom,single-hole,brushed,nickel"),
  p("HS-FA-702", "harbor", "faucet", "Single-hole bathroom faucet matte black", "each", 1, 129, 5, "bathroom,single-hole,matte,black"),
  p("HS-FA-703", "harbor", "faucet", "Pull-down kitchen faucet matte black", "each", 1, 189, 7, "kitchen,pull-down,matte,black"),
  p("HS-FA-704", "harbor", "faucet", "Pull-down kitchen faucet brushed brass", "each", 1, 236, 11, "kitchen,pull-down,brushed,brass"),
  p("AO-LT-801", "alder", "light fixture", "Pendant light 12in matte black", "each", 1, 96, 8, "pendant,12in,matte,black"),
  p("AO-LT-802", "alder", "light fixture", "Pendant light 12in brushed brass", "each", 1, 124, 8, "pendant,12in,brushed,brass"),
  p("AO-LT-803", "alder", "light fixture", "Vanity wall light 24in brushed nickel", "each", 1, 88, 6, "vanity,wall,24in,brushed,nickel"),
  p("AO-VN-901", "alder", "vanity", "Bathroom vanity 36in white oak", "each", 1, 640, 24, "bathroom,36in,oak,white"),
  p("AO-VN-902", "alder", "vanity", "Bathroom vanity 60in double white oak", "each", 1, 1180, 28, "bathroom,60in,double,oak,white"),
];
